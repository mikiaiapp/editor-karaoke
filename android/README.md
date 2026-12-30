# 📺 Karaoke Miki (app de Android TV)

La app para cantar en la tele. Lee las canciones de tu servidor por la red de casa y puntúa tu voz con los micrófonos USB.

👉 **Cómo instalarla y usarla (sin saber de informática):** [../docs/android-tv.md](../docs/android-tv.md)

## Para quien quiera compilarla

Necesitas JDK 17, el SDK de Android 34 y Gradle 8.9 (o Android Studio, que lo trae todo):

```
gradle testDebugUnitTest assembleDebug
```

El `.apk` queda en `app/build/outputs/apk/debug/app-debug.apk`. Para que la tele ofrezca actualizaciones, sube `versionCode` y `versionName` en `app/build.gradle.kts` y copia el `KaraokeMiki-X.Y.apk` nuevo a la carpeta de canciones.

Código en Kotlin sin dependencias raras: SMB (`smbj`), vídeo (VLC), tests unitarios de puntuación y formato UltraStar.
