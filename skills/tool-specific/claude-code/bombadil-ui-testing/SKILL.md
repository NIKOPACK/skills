---
name: "bombadil-ui-testing"
description: "Use when testing a web app or terminal/CLI/TUI app with Bombadil (property-based UI fuzzing): install it, write a spec.ts, run, and debug violations."
---

# Bombadil: property-based testing for web and terminal UIs

Bombadil (github.com/antithesishq/bombadil, written against v0.8.x) explores a UI on its own with random actions and checks *properties* (rules that must hold in every state) as it goes. You do not write step-by-step test scripts. You write a TypeScript spec that exports **properties** and **action generators**, and Bombadil runs this loop: capture state, check properties, pick an action, wait for the next event, repeat.

Use it after changing UI code to catch regressions that scripted tests miss: crashes, console errors, HTTP 5xx, broken invariants, stuck spinners, bad exit codes.

## 1. Install

Prefer npm in a JS project. It also provides the types:

```bash
npm install --save-dev @antithesishq/bombadil
npx bombadil --version
```

Otherwise download the binary from GitHub releases (`bombadil-x86_64-linux`, `bombadil-aarch64-darwin`), or use Docker (`antithesishq/bombadil:<version>`). It supports macOS and Linux only. The browser driver needs Chrome or Chromium, found on PATH or through the `CHROME` env var.

## 2. Smoke run first (no spec)

Run the defaults against a running dev server before writing anything:

```bash
# browser: headless, bounded, stop on the first bug
npx bombadil browser test --headless --time-limit=2m --exit-on-violation \
  --output-path ./bombadil-out/run1.bin http://localhost:3000

# terminal: put the command under test after `--`
npx bombadil terminal test --time-limit=1m --exit-on-violation \
  --output-path ./bombadil-out/run1.bin -- my-cli --some-arg
```

Rules for agents:
- **Always pass `--time-limit`.** Without it the run continues until Ctrl+C. Also pass `--headless` for the browser, because the default opens a visible window. In containers, add `--no-sandbox`.
- `--output-path` names a **file**, and its parent directory must already exist (`mkdir -p bombadil-out`). Add `--output-path-overwrite` to replace an existing file.
- **Exit codes:** `0` means it finished with no violation (reaching the time limit counts as finished). For `browser test`, `2` means a property was violated and `1` means some other error. **For `terminal test` (0.8.0), a violation exits with `1`**, the same as an error. Do not rely on the exit code alone: check stdout for `violation(s) reported`, `Exited due to violation` or `was violated`.
- The browser only explores the origin's scheme, host and port. Widen that with `--allow-url '*://*.example.com/*'`, repeatable, and include the origin yourself.
- For auth, use `--cookie NAME=VALUE` or `--header KEY=VALUE` (both repeatable), or a custom action (see below).

## 3. Write a spec

Put it at `bombadil/spec.ts`. The top-level module may export **only** properties and action generators, and every export is used. Run it like this:

```bash
npx bombadil browser test --headless --time-limit=5m --exit-on-violation http://localhost:3000 bombadil/spec.ts
npx bombadil terminal test --specification=bombadil/spec.ts --time-limit=2m -- my-cli
```

**Type-check the spec before every run.** A wrong field name never fails at runtime. For example, `fingerprint.text_content` has to be `textContent`. If you get it wrong, a filter silently matches nothing. Run `npm i -D typescript` and add a `tsconfig.json` like this:

```json
{ "compilerOptions": { "target": "ES2022", "module": "ESNext", "moduleResolution": "Bundler", "strict": true, "noEmit": true,
    "lib": ["ES2022", "DOM"], "allowImportingTsExtensions": true, "skipLibCheck": true }, "include": ["bombadil/**/*.ts"] }
```

Then run `npx tsc -p .` and fix every error. The one exception: the npm 0.8.0 package ships no types for `@antithesishq/bombadil/browser/extras/resources`, but the module works at runtime. Put `// @ts-ignore` above that import.

### Browser template

```typescript
import { always, eventually, now, next } from "@antithesishq/bombadil";
import { extract, actions, weighted } from "@antithesishq/bombadil/browser";
export * from "@antithesishq/bombadil/browser/defaults";

// Extractors run in the page on every captured state and return JSON-serializable data.
// NaN/undefined serialize to null, so return explicit values. Return null for "not on this page",
// and make garbage visible instead of letting it silently become null.
const cartCount = extract((s) => {
  const el = s.document.querySelector("#cart-count");
  if (!el) return null;
  const n = Number(el.textContent);
  return Number.isFinite(n) ? n : -999;
});
const errorText = extract((s) => s.document.querySelector(".error")?.textContent ?? null);

// Invariant
export const cartNeverNegative = always(() => cartCount.current === null || cartCount.current >= 0);

// Guarantee: errors go away within 5s
export const errorDisappears = always(
  now(() => errorText.current !== null).implies(
    eventually(() => errorText.current === null).within(5, "seconds"),
  ),
);

// State machine: the count only changes by -1, 0 or +1 per step
// Treat null (element absent, e.g. mid-navigation) as "no constraint", or this fires spuriously.
const step = (d: number) =>
  now(() => {
    const c = cartCount.current;
    return next(() => c === null || cartCount.current === null || cartCount.current === c + d);
  });
export const cartStepsByOne = always(step(0).or(step(1)).or(step(-1)));
```

The browser defaults (`export *`) give you these:
- Properties: `noHttpErrorCodes`, `noUncaughtExceptions`, `noUnhandledPromiseRejections`, `noConsoleErrors`.
- Action generator `defaultActions`, which is `weighted` from `clicks`, `inputs`, `scroll`, `navigation` (back, forward, reload) and `waitOnce`.

To pick only some defaults, import them from `@antithesishq/bombadil/browser/defaults/properties` and `.../browser/defaults/actions` and re-export the ones you want.

The browser `state` contains `document`, `window`, `navigationHistory`, `errors.uncaughtExceptions`, `console`, `lastAction` and `resources` (heap and DOM metrics).

### Terminal template

```typescript
import { always, eventually } from "@antithesishq/bombadil";
import { extract, actions, weighted } from "@antithesishq/bombadil/terminal";
import { CharSet } from "@antithesishq/bombadil/actions";
import { typeFromSet, CharSets } from "@antithesishq/bombadil/terminal/defaults/actions";
export { exitSuccess, noReplacementChars } from "@antithesishq/bombadil/terminal/defaults";

const screen = extract((s) => {
  const lines: string[] = [];
  for (let i = 0; i < s.grid.size.rows; i++) lines.push(s.grid.rowText(i));
  return lines;
});

export const noPanic = always(() => !screen.current.some((l) => l.includes("panicked at")));

export const inputs = weighted([
  [10, typeFromSet(CharSets.UNICODE_SAFE)],
  [5, typeFromSet(CharSets.CONTROL_COMMON)],
  [3, actions(() => [{ TypeText: { Regexp: "help\n" } }, { TypeText: { Regexp: "add [0-9]{1,4}\n" } }])],
  [1, actions(() => [{ Resize: { columns: [80, 160], rows: [24, 60] } }])],
]);
```

The terminal defaults give you the properties `exitSuccess` and `noReplacementChars`, and the action generator `typeBasicInput`. These are minimal, so add domain properties.

The terminal `state` contains:
- `grid` (`size`, `rowText(i)`, `row(i)` giving cells with `contents` and `style`)
- `scrollback`, `scrollOffset`, `cursor`
- `exitStatus`, which is `{code, signal}` or null
- `lastAction`

The available CharSets are `UNICODE_SAFE`, `ASCII_PRINTABLE`, `CONTROL_COMMON`, `CONTROL_EDITING`, `CONTROL_ARROWS`, `CONTROL_NAVIGATION` and `CONTROL_ALL`. You can also build one with `CharSet.fromLiterals(...)`.

## 4. Spec language cheat sheet

**Cells.** `extract(fn)` returns a `Cell<T>`. Read it with `.current` inside thunks only, and derive new cells with `.map(f)`. Define extractors at module top level.

**Formulas.** These come from `@antithesishq/bombadil`:
- `always(x)`: x holds now and in every future state.
- `eventually(x)`: x holds now or later. Add `.within(n, "seconds" | "milliseconds")` to bound it.
- `next(x)`: x holds in the next state.
- `now(x)`: turns a thunk into a formula, which you need before using connectives.
- Connectives: `.and()`, `.or()`, `.implies()`, `not(x)` or `x.not()`.

Pass a **thunk** such as `() => bool`, not a bool. To compare against a past value, read the cell in an outer thunk and close over it in the inner one (see the state machine example).

**Action generators.**
- `actions(() => [...templates])`: return only actions that are valid in the current state, and `[]` otherwise.
- `weighted([[w, gen], ...])` sets relative probabilities.
- `gen.filter(f)`, `gen.map(f)` and `gen.flatMap(f)` transform a generator, and `isAction(a, "Click")` narrows the type.
- `gen.when(cellOrFn)` runs the generator only while the condition is true.
- `branch` and `leaf` from `@antithesishq/bombadil/actions` let you build trees by hand.

**Browser action templates:**
- `"Back"`, `"Forward"`, `"Reload"`, `"Wait"`
- `{Click: {fingerprint, point}}` and `{DoubleClick: ...}`. Get `fingerprint` from `getFingerprint(el)`, exported by `/browser`.
- `{TypeText: {text: {Regexp: "..."}}}`, `{PressKey: {code}}`
- `{ScrollUp|ScrollDown: {origin, distance}}`, `{MouseDrag: ...}`
- `{SetFileInputFiles: {selector, files}}`, `{SetViewport: {width, height}}`

Numeric fields accept a `Range`, either `n` or `[min, max]`.

**Terminal action templates:**
- `{TypeText: <StringGenerator>}`, where the generator is `{Regexp: "..."}` or a CharSet.
- `{Resize: {columns, rows}}`
- `{Click: {row, column}}`
- `{ScrollUp: {}}` and `{ScrollDown: {}}`

**Custom actions (browser only).** Use these to get past login or consent screens quickly:

```typescript
import { registerCustomAction, actions, extract } from "@antithesishq/bombadil/browser";
const onLogin = extract((s) => s.document.querySelector("form#login") !== null);
const login = registerCustomAction("login", async (document, _window, user: string) => {
  const input = document.querySelector<HTMLInputElement>("#user")!;
  input.value = user; input.dispatchEvent(new Event("input", { bubbles: true }));
  document.querySelector<HTMLButtonElement>("form#login [type=submit]")!.click();
});
export const doLogin = actions(() => (onLogin.current ? [login("test-user")] : []));
```

**Leak detection (browser extra):**

```typescript
import { noResourceLeak } from "@antithesishq/bombadil/browser/extras/resources";
export const noDomLeak = noResourceLeak({ metric: "dom_nodes", growthLimit: 500, windowMillis: 1000 });
```

The available metrics are `js_heap_used`, `js_heap_total`, `dom_nodes`, `js_event_listeners` and `layout_objects`. Prefer `dom_nodes` or listeners, because the heap is noisy.

**Regexp generators.** In Bombadil's `Regexp`, `\d` matches **Unicode** digits such as `𝟸`, `꧴` and `᱐`. Use `[0-9]` when you mean ASCII digits. Keep `\d` only when you want to fuzz Unicode-digit handling.

**Imports.** Relative modules and JSON work. Text and binary files work with `with { type: "text" }` or `with { type: "binary" }`. The runtime is a limited JS engine (boa), not Node, so npm packages that use Node APIs will fail.

## 5. Debug a violation (agent loop)

1. Read the run's stdout. Bombadil prints the violated property and ready-made `inspect` and `--reproduce` commands.
2. Read the trace. Start with the plain listing, which is compact (one action per state, and violated properties are marked). Use JSON only to pull specific fields, because each JSON line is many KB:
   ```bash
   npx bombadil trace ./bombadil-out/run1.bin | tail -n 20            # or: --state 40..50
   # last state's violations and extractor values (keys: index, metadata.{action,state,snapshots,violations})
   npx bombadil trace ./bombadil-out/run1.bin --json | tail -n 1 | \
     python3 -c 'import json,sys; m=json.load(sys.stdin)["metadata"]; print(json.dumps({"action":m["action"],"violations":m["violations"],"snapshots":m["snapshots"]})[:4000])'
   npx bombadil trace ./bombadil-out/run1.bin --screenshots ./bombadil-out/shots   # browser: look at the PNGs
   npx bombadil trace ./bombadil-out/run1.bin --screen                 # terminal: the screen the properties saw
   ```
3. Optionally shrink the trace to a minimal action sequence. This is experimental, and you must use the **same options** as the original run:
   `npx bombadil browser shrink --headless --trace ./bombadil-out/run1.bin --output-path ./bombadil-out/min.bin http://localhost:3000 bombadil/spec.ts`
   `npx bombadil terminal shrink --specification=bombadil/spec.ts --trace ./bombadil-out/run1.bin --output-path ./bombadil-out/min.bin -- my-cli`
   If more than one property was violated, shrink refuses to run until you name one with `--property <name>`. Browser shrinks take seconds. Terminal shrinks take about a minute for a few hundred actions.
4. Decide whether it is a real bug or a bad spec. A property that is too strict, or an action that is invalid in the current state, is a spec bug, so fix the spec, not the app.
5. Fix the code, then confirm with a replay. Keep options identical, and note that `--reproduce` cannot be combined with `--time-limit` or `--exit-on-violation`:
   `npx bombadil browser test --headless --reproduce=./bombadil-out/run1.bin http://localhost:3000 bombadil/spec.ts`
   Replays can diverge after UI changes. If one does, run a fresh bounded test instead.
6. Re-run a normal bounded test to make sure nothing new broke.

For a person, `npx bombadil browser inspect <trace>` opens an interactive viewer on port 1073. Pass `--no-open` in headless environments.

## 6. CI

```yaml
- uses: antithesishq/bombadil-action@v2
  with:
    driver: browser            # or: terminal (and use `command:` instead of `origin:`)
    origin: http://localhost:3000
    specification: ./bombadil/spec.ts
    time-limit: 5m
    exit-on-violation: true
    output-path: bombadil-output
```

## Pitfalls

- If you export both a filtered generator and the original, the original still runs. Export only the filtered one.
- Never export helper values other than properties and generators from the top-level spec.
- Extractor results must be JSON-serializable. Return data, not DOM nodes.
- Version 0.x has breaking changes: the 0.8 trace format is incompatible with older versions. Pin the npm version and make sure the CLI and types match.
- For faster browser runs, use `--chrome-variant headless-shell` (experimental, up to 4x faster, and it implies `--headless`). It needs `chrome-headless-shell` on PATH or in `CHROME=/path/to/chrome-headless-shell`. Install it with `npx @puppeteer/browsers install chrome-headless-shell@stable`, or reuse Playwright's copy under its `chromium_headless_shell-*` browsers folder.
- Tests are random. A clean run is evidence, not proof. Use longer `--time-limit` values in CI or nightly jobs.