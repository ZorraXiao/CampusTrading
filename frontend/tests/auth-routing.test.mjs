import test from 'node:test'
import assert from 'node:assert/strict'
import { resolveSafeRedirect } from '../src/utils/redirect.js'

test('resolveSafeRedirect allows safe in-site paths and query strings', () => {
  assert.equal(resolveSafeRedirect('/products/create', false), '/products/create')
  assert.equal(resolveSafeRedirect('/products?keyword=book#top', false), '/products?keyword=book#top')
  assert.equal(resolveSafeRedirect(['/profile/posts'], false), '/profile/posts')
})

test('resolveSafeRedirect blocks open redirects and login loops', () => {
  assert.equal(resolveSafeRedirect('https://evil.example', false), '/')
  assert.equal(resolveSafeRedirect('//evil.example/path', false), '/')
  assert.equal(resolveSafeRedirect('/\\evil.example', true), '/admin')
  assert.equal(resolveSafeRedirect('/login?redirect=/', false), '/')
  assert.equal(resolveSafeRedirect('/login', true), '/admin')
})

test('resolveSafeRedirect enforces admin boundary on /admin paths', () => {
  assert.equal(resolveSafeRedirect('/admin/users', false), '/')
  assert.equal(resolveSafeRedirect('/admin', false), '/')
  assert.equal(resolveSafeRedirect('/admin/users', true), '/admin/users')
  assert.equal(resolveSafeRedirect('', true), '/admin')
  assert.equal(resolveSafeRedirect(undefined, false), '/')
})
