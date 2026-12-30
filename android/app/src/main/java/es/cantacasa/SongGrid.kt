package es.cantacasa

import android.content.Context
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.text.TextUtils
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.BaseAdapter
import android.widget.ImageView
import android.widget.LinearLayout
import android.widget.TextView

data class Tile(val title: String, val subtitle: String, val folder: String, val artist: String? = null, val duet: Boolean = false)

class SongGrid(private val context: Context, private val tiles: List<Tile>) : BaseAdapter() {
    override fun getCount() = tiles.size
    override fun getItem(position: Int) = tiles[position]
    override fun getItemId(position: Int) = position.toLong()

    private class Card(val image: CoverView, val title: TextView, val artist: TextView)

    override fun getView(position: Int, old: View?, parent: ViewGroup): View {
        val view = old ?: create()
        val card = view.tag as Card
        val tile = tiles[position]
        card.title.text = tile.title
        card.image.duet = tile.duet
        view.scaleX = 1f
        view.scaleY = 1f
        card.artist.text = tile.subtitle
        Covers.load(context.applicationContext, tile.folder, card.image, tile.artist)
        return view
    }

    private fun create() = LinearLayout(context).apply {
        orientation = LinearLayout.VERTICAL
        background = GradientDrawable(
            GradientDrawable.Orientation.TOP_BOTTOM, intArrayOf(0x55CE93D8, 0x22000000)
        ).apply { cornerRadius = context.dp(14).toFloat() }
        setPadding(context.dp(8), context.dp(8), context.dp(8), context.dp(8))
        val image = CoverView(context).apply {
            scaleType = ImageView.ScaleType.CENTER_CROP
            // Lo que se ve mientras no hay carátula
            background = context.rounded(0xFF6A1B9A.toInt())
        }
        fun line(size: Float, color: Int) = TextView(context).apply {
            textSize = size
            setTextColor(color)
            gravity = Gravity.CENTER
            isSingleLine = true
            ellipsize = TextUtils.TruncateAt.END
        }
        val title = line(16f, Color.WHITE)
        val artist = line(13f, 0xFFCE93D8.toInt())
        addView(image, LinearLayout.LayoutParams(-1, context.dp(120)))
        addView(title)
        addView(artist)
        tag = Card(image, title, artist)
    }
}
