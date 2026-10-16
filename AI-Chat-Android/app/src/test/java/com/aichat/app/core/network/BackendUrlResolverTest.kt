package com.aichat.app.core.network

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class BackendUrlResolverTest {
    private val resolver = BackendUrlResolver("https://example.test/api/")

    @Test
    fun `resolves absolute and relative URLs with queries`() {
        assertEquals("https://cdn.test/a.png?x=1", resolver.resolve("https://cdn.test/a.png?x=1"))
        assertEquals("https://example.test/static/a.png?x=1", resolver.resolve("/static/a.png?x=1"))
        assertEquals("https://example.test/api/static/a.png", resolver.resolve("static/a.png"))
    }

    @Test
    fun `keeps local URI and rejects empty value`() {
        assertEquals("content://media/1", resolver.resolve("content://media/1"))
        assertNull(resolver.resolve("  "))
        assertNull(resolver.resolve(null))
    }
}
