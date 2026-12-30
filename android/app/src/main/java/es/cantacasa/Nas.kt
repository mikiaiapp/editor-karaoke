package es.cantacasa

import android.content.Context
import android.net.Uri
import androidx.media3.common.C
import androidx.media3.datasource.BaseDataSource
import androidx.media3.datasource.DataSource
import androidx.media3.datasource.DataSpec
import com.hierynomus.msdtyp.AccessMask
import com.hierynomus.msfscc.FileAttributes
import com.hierynomus.mssmb2.SMB2CreateDisposition
import com.hierynomus.mssmb2.SMB2ShareAccess
import com.hierynomus.smbj.SMBClient
import com.hierynomus.smbj.auth.AuthenticationContext
import com.hierynomus.smbj.share.DiskShare
import com.rapid7.client.dcerpc.mssrvs.ServerService
import com.rapid7.client.dcerpc.transport.SMBTransportFactories
import java.io.IOException
import java.util.EnumSet

data class Entry(val name: String, val isDir: Boolean, val stamp: String = "")

fun Context.prefs() = getSharedPreferences("cantacasa", Context.MODE_PRIVATE)

/** Acceso de solo lectura a la carpeta compartida del NAS. */
object Nas {
    private var share: DiskShare? = null
    private var client: SMBClient? = null
    private var root = ""

    @Synchronized
    private fun share(context: Context): DiskShare {
        share?.takeIf { it.isConnected }?.let { return it }
        close()
        val p = context.prefs()
        val smb = SMBClient()
        val user = p.getString("user", "")!!
        val auth = if (user.isEmpty()) AuthenticationContext.guest()
        else AuthenticationContext(user, p.getString("password", "")!!.toCharArray(), "")
        val (name, folder) = sharePath(p.getString("share", "")!!, p.getString("folder", "")!!)
        val disk = smb.connect(p.getString("host", "")!!.trim('\\', '/')).authenticate(auth)
            .connectShare(name) as DiskShare
        root = folder
        client = smb
        share = disk
        return disk
    }

    @Synchronized
    fun close() {
        runCatching { client?.close() }
        client = null
        share = null
    }

    private fun full(path: String) = listOf(root, path.replace('/', '\\')).filter { it.isNotEmpty() }.joinToString("\\")

    // La conexión puede haber muerto sin que se note (aparato dormido, red): se rehace y se repite
    private fun <T> retry(block: () -> T): T = runCatching(block).getOrElse {
        close()
        block()
    }

    fun list(context: Context, path: String): List<Entry> = retry {
        val disk = share(context)
        disk.list(full(path))
            .filter { !it.fileName.startsWith(".") && it.fileName != "@eaDir" && it.fileName != "#recycle" }
            .map {
                Entry(
                    it.fileName, it.fileAttributes and FileAttributes.FILE_ATTRIBUTE_DIRECTORY.value != 0L,
                    "${it.endOfFile}-${it.lastWriteTime.toEpochMillis()}"
                )
            }
    }

    fun open(context: Context, path: String): com.hierynomus.smbj.share.File = retry {
        share(context).openFile(
            full(path), EnumSet.of(AccessMask.GENERIC_READ), null,
            EnumSet.of(SMB2ShareAccess.FILE_SHARE_READ), SMB2CreateDisposition.FILE_OPEN, null
        )
    }

    fun read(context: Context, path: String): ByteArray =
        open(context, path).use { f -> f.inputStream.use { it.readBytes() } }

    private fun <T> browse(host: String, user: String, password: String, block: (com.hierynomus.smbj.session.Session) -> T): T =
        SMBClient().use { smb ->
            val auth = if (user.isEmpty()) AuthenticationContext.guest()
            else AuthenticationContext(user, password.toCharArray(), "")
            smb.connect(host.trim('\\', '/')).use { block(it.authenticate(auth)) }
        }

    /** Carpetas compartidas de disco del servidor, sin las ocultas. */
    fun shares(host: String, user: String, password: String): List<String> = browse(host, user, password) { session ->
        ServerService(SMBTransportFactories.SRVSVC.getTransport(session)).shares1
            .filter { it.type == 0 && !it.netName.endsWith("$") }.map { it.netName }.sortedBy { it.lowercase() }
    }

    fun folders(host: String, user: String, password: String, share: String, path: String): List<String> =
        browse(host, user, password) { session ->
            (session.connectShare(share) as DiskShare).list(path)
                .filter {
                    it.fileAttributes and FileAttributes.FILE_ATTRIBUTE_DIRECTORY.value != 0L &&
                        !it.fileName.startsWith(".") && it.fileName != "@eaDir" && it.fileName != "#recycle"
                }
                .map { it.fileName }.sortedBy { it.lowercase() }
        }

    /** Solo para los ficheros propios de la app; las canciones nunca se escriben. */
    fun write(context: Context, path: String, bytes: ByteArray) {
        val disk = share(context)
        disk.openFile(
            full(path), EnumSet.of(AccessMask.GENERIC_WRITE), null, EnumSet.noneOf(SMB2ShareAccess::class.java),
            SMB2CreateDisposition.FILE_OVERWRITE_IF, null
        ).use { f -> f.outputStream.use { it.write(bytes) } }
    }

    /** Mueve una canción a «.papelera» (nunca la borra): su carpeta entera o, si hay otras versiones, solo su .txt. */
    fun moveToTrash(context: Context, folder: String, txt: String?, stamp: String) {
        ensureDir(context, ".papelera")
        val disk = share(context)
        val target = ".papelera\\" + folder.substringAfterLast('/') + "__" + stamp
        val all = EnumSet.of(SMB2ShareAccess.FILE_SHARE_READ, SMB2ShareAccess.FILE_SHARE_WRITE, SMB2ShareAccess.FILE_SHARE_DELETE)
        if (txt == null) {
            disk.openDirectory(full(folder), EnumSet.of(AccessMask.DELETE), null, all, SMB2CreateDisposition.FILE_OPEN, null)
                .use { it.rename(full(target)) }
        } else {
            disk.mkdir(full(target))
            disk.openFile(full(join(folder, txt)), EnumSet.of(AccessMask.DELETE), null, all, SMB2CreateDisposition.FILE_OPEN, null)
                .use { it.rename(full(target + "\\" + txt)) }
        }
    }

    /** Crea una carpeta de la biblioteca si no existe (para los ficheros propios de la app, p. ej. la cola de edición). */
    fun ensureDir(context: Context, path: String) {
        val disk = share(context)
        if (!disk.folderExists(full(path))) disk.mkdir(full(path))
    }

    fun uri(path: String): Uri = Uri.Builder().scheme("nas").path(path).build()
}

class NasDataSource(private val context: Context) : BaseDataSource(true) {
    private var file: com.hierynomus.smbj.share.File? = null
    private var uri: Uri? = null
    private var position = 0L
    private var remaining = 0L
    private val cache = ByteArray(1 shl 20)
    private var cacheStart = 0L
    private var cacheSize = 0

    override fun open(dataSpec: DataSpec): Long {
        uri = dataSpec.uri
        transferInitializing(dataSpec)
        try {
            val f = Nas.open(context, dataSpec.uri.path!!.trimStart('/'))
            file = f
            position = dataSpec.position
            cacheSize = 0
            val size = f.fileInformation.standardInformation.endOfFile
            remaining = if (dataSpec.length == C.LENGTH_UNSET.toLong()) size - position else dataSpec.length
        } catch (e: Exception) {
            throw IOException(e)
        }
        transferStarted(dataSpec)
        return remaining
    }

    override fun read(buffer: ByteArray, offset: Int, length: Int): Int {
        if (length == 0) return 0
        if (remaining <= 0) return C.RESULT_END_OF_INPUT
        if (position < cacheStart || position >= cacheStart + cacheSize) {
            val got = try {
                file!!.read(cache, position, 0, cache.size)
            } catch (e: Exception) {
                throw IOException(e)
            }
            if (got <= 0) return C.RESULT_END_OF_INPUT
            cacheStart = position
            cacheSize = got
        }
        val from = (position - cacheStart).toInt()
        val n = minOf(length.toLong(), remaining, (cacheSize - from).toLong()).toInt()
        cache.copyInto(buffer, offset, from, from + n)
        position += n
        remaining -= n
        bytesTransferred(n)
        return n
    }

    override fun getUri() = uri

    override fun close() {
        runCatching { file?.close() }
        if (file != null) transferEnded()
        file = null
    }

    class Factory(private val context: Context) : DataSource.Factory {
        override fun createDataSource() = NasDataSource(context)
    }
}
