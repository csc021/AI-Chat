package com.aichat.app.viewmodel

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class MediaUploadContractTest {
    @Test
    fun `supported image MIME is normalized and keeps matching extension`() {
        assertEquals(SupportedImageUpload("image/jpeg", ".jpg"), supportedImageUpload("image/jpg"))
        assertEquals(SupportedImageUpload("image/png", ".png"), supportedImageUpload("image/png"))
        assertEquals(SupportedImageUpload("image/webp", ".webp"), supportedImageUpload("image/webp; charset=binary"))
    }

    @Test
    fun `wildcard and unsupported image MIME are rejected`() {
        assertNull(supportedImageUpload("image/*"))
        assertNull(supportedImageUpload("image/gif"))
        assertNull(supportedImageUpload("image/heic"))
        assertNull(supportedImageUpload(null))
    }
}
