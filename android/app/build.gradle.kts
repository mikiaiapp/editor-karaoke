plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "es.cantacasa"
    compileSdk = 34
    defaultConfig {
        applicationId = "es.cantacasa"
        minSdk = 26
        targetSdk = 34
        versionCode = 63
        versionName = "0.63"
        ndk { abiFilters += listOf("armeabi-v7a", "arm64-v8a") }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions { jvmTarget = "17" }
    packaging {
        resources.excludes += "META-INF/**"
        jniLibs.useLegacyPackaging = true
    }
}

dependencies {
    implementation("androidx.media3:media3-exoplayer:1.4.1")
    implementation("com.hierynomus:smbj:0.13.0")
    implementation("com.google.zxing:core:3.5.3")
    implementation("org.videolan.android:libvlc-all:3.6.0")
    implementation("com.rapid7.client:dcerpc:0.12.1") {
        // smbj ya trae la versión nueva de BouncyCastle
        exclude(group = "org.bouncycastle", module = "bcprov-jdk15on")
    }
    testImplementation("junit:junit:4.13.2")
}
