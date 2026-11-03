import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

const css = await readFile(new URL('../../src/theme.css', import.meta.url), 'utf8');
const styles = await readFile(new URL('../../src/style.css', import.meta.url), 'utf8');
function palette(name) {
  const block = css.match(new RegExp(`\\[data-theme="${name}"\\]\\s*\\{([\\s\\S]*?)\\}`));
  assert.ok(block, `${name} palette exists`);
  return Object.fromEntries([...block[1].matchAll(/(--[a-z-]+):\s*(#[0-9a-f]{6,8})/g)].map(match => [match[1], match[2]]));
}
function luminance(hex) {
  assert.match(hex, /^#[0-9a-f]{6}$/i, 'contrast colors must be opaque');
  const [r, g, b] = [1, 3, 5].map(offset => parseInt(hex.slice(offset, offset + 2), 16) / 255).map(value => value <= .04045 ? value / 12.92 : ((value + .055) / 1.055) ** 2.4);
  return .2126 * r + .7152 * g + .0722 * b;
}
function contrast(a, b) {
  const values = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (values[0] + .05) / (values[1] + .05);
}
for (const theme of ['light', 'dark']) {
  test(`${theme}: text and semantic states meet 4.5:1, controls/focus meet 3:1`, () => {
    const p = palette(theme);
    const checks = [];
    for (const background of ['--canvas', '--surface', '--surface-muted', '--accent-subtle']) {
      for (const foreground of ['--text', '--text-muted', '--accent']) checks.push([foreground, background, 4.5]);
      for (const foreground of ['--border', '--focus']) checks.push([foreground, background, 3]);
    }
    for (const state of ['danger', 'success', 'warning']) {
      for (const background of ['--surface', '--surface-muted', `--${state}-subtle`]) checks.push([`--${state}`, background, 4.5]);
    }
    for (const background of ['--accent', '--accent-hover']) checks.push(['--on-accent', background, 4.5]);
    for (const [foreground, background, required] of checks) {
      const actual = contrast(p[foreground], p[background]);
      assert.ok(actual >= required, `${theme} ${foreground}/${background}: ${actual.toFixed(2)} < ${required}`);
    }
    const textRatios = checks.filter(([, , required]) => required === 4.5).map(([foreground, background]) => contrast(p[foreground], p[background]));
    const uiRatios = checks.filter(([, , required]) => required === 3).map(([foreground, background]) => contrast(p[foreground], p[background]));
    console.log(`${theme}: minimum text ${Math.min(...textRatios).toFixed(2)}:1; border/focus ${Math.min(...uiRatios).toFixed(2)}:1`);
  });
}

test('application colors use semantic tokens and disabled controls retain opacity', () => {
  assert.doesNotMatch(styles, /#[0-9a-f]{3,8}\b/i);
  assert.match(styles, /@import "\.\/theme\.css"/);
  assert.doesNotMatch(styles, /button:disabled\{opacity:\.\d/);
  assert.doesNotMatch(styles, /\.widget-tools\{[^}]*opacity:\.\d/);
  assert.match(styles, /\.theme-controls \.icon-button\[aria-pressed="true"\]/);
});

test('dark structural backgrounds are neutral charcoal, distinct from each other', () => {
  const p = palette('dark');
  for (const name of ['--canvas', '--surface', '--surface-muted', '--chrome', '--divider']) {
    const channels = [1, 3, 5].map(offset => p[name].slice(offset, offset + 2));
    assert.equal(new Set(channels).size, 1, `${name} must have no blue color cast`);
  }
  assert.ok(luminance(p['--canvas']) < luminance(p['--surface']));
  assert.ok(luminance(p['--surface']) < luminance(p['--surface-muted']));
});
