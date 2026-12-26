import test from 'node:test'
import assert from 'node:assert/strict'
import { escapeHtml, renderMarkdown } from '../src/utils/markdown.js'

// Every "<" in the output must start a tag the renderer itself produces.
const tags = (html) => [...html.matchAll(/<\/?([a-z0-9]+)/gi)].map((m) => m[1].toLowerCase())
const ALLOWED = new Set(['p', 'br', 'h2', 'h3', 'h4', 'h5', 'ul', 'ol', 'li', 'strong', 'em', 'code', 'pre', 'blockquote', 'hr', 'a'])

test('markup in untrusted text is neutralized', () => {
  for (const payload of [
    '<img src=x onerror=alert(1)>',
    '<script>alert(1)</script>',
    '**<img onerror=alert(1) src=x>**',
    '> <script>alert(1)</script>',
    '- <svg onload=alert(1)>',
    '```\n<script>alert(1)</script>\n```',
  ]) {
    const html = renderMarkdown(payload)
    assert.ok(tags(html).every((tag) => ALLOWED.has(tag)), html)
    assert.ok(html.includes('&lt;'), html)
  }
  assert.equal(escapeHtml(`<a b="c">'&`), '&lt;a b=&quot;c&quot;&gt;&#39;&amp;')
})

test('only http(s) links become anchors', () => {
  assert.ok(renderMarkdown('[x](javascript:alert(1))').includes('<a ') === false)
  assert.ok(renderMarkdown('[x](data:text/html,hi)').includes('<a ') === false)
  const html = renderMarkdown('[docs](https://example.com/a_b_c)')
  assert.ok(html.includes('<a href="https://example.com/a_b_c" target="_blank" rel="noopener noreferrer">docs</a>'), html)
  const quoted = renderMarkdown('[q](https://example.com/"onmouseover="alert)')
  assert.ok(!quoted.includes('"onmouseover="'), quoted)
})

test('normal markdown still renders', () => {
  const html = renderMarkdown('### Title\n\n> quoted\n\n- one\n- two\n\n**bold** and `code`')
  assert.match(html, /<h4 class="md-h4">Title<\/h4>/)
  assert.match(html, /<blockquote class="md-quote">quoted<\/blockquote>/)
  assert.match(html, /<ul class="md-ul"><li class="md-li" data-level="0">one<\/li>/)
  assert.match(html, /<strong>bold<\/strong>/)
  assert.match(html, /<code class="inline-code">code<\/code>/)
  assert.equal(renderMarkdown(''), '')
})
