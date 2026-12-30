package es.cantacasa

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class VolumeTest {
    @Test fun amplifiesQuietSound() {
        assertEquals(2f, Leveller(6.0206f, 44100).factor(1000), 0.001f)
        assertEquals(0.5f, Leveller(-6.0206f, 44100).factor(30000), 0.001f)
    }

    @Test fun holdsPeaksAndRecovers() {
        val leveller = Leveller(12f, 1000)
        assertTrue(30000 * leveller.factor(30000) <= 32001f)
        var factor = 0f
        repeat(2000) { factor = leveller.factor(100) }
        assertEquals(3.981f, factor, 0.01f)
    }
}
