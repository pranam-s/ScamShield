# TypeScript / React Native style guide (frontend)

These conventions apply to `frontend/`. The Python side has its own guide
(python.md). Where Expo's own template code disagrees with this document,
this document wins.

## Toolchain

- TypeScript runs in strict mode, so `npx tsc --noEmit` must be clean.
  `@ts-ignore`, `@ts-expect-error` and other suppressions need a documented,
  reviewed reason for that exact site.
- Component tests use jest via jest-expo and `@testing-library/react-native`,
  not react-test-renderer (deprecated in React 19), and v14's `render` is
  async: `await render(...)`.
- Knip (`npx knip`) must run clean, with `knip.json` listing the RN platform
  files (`.ios.tsx`, `.web.ts`) as entries. Put platform twins of a used file
  there rather than in an ignore list.
- `expo-doctor` must pass after any dependency change.

## Dependencies

- Take versions from Expo's bundled dependency table for the current SDK
  (`node_modules/expo/bundledNativeModules.json`) via `npx expo install`, and
  do not hand-pin React Native ecosystem versions.
- Every declared dependency must be imported somewhere, consumed by a config
  file, or removed. When Expo Router vendors a helper (React Navigation, e.g.
  `PlatformPressable`), import it from `expo-router/react-navigation` rather
  than adding a standalone package, since the pre-SDK-58 deep-import paths
  were removed.
- Never inline an endpoint URL in a screen. Backend addresses live in
  `constants/Api.ts`.

## React and Expo conventions

- Use function components only, with hooks for side effects, and no class
  components.
- Prefer Expo modules over community equivalents when both exist (expo-audio
  over expo-av, expo-file-system's `File` API over the legacy functions,
  expo-crypto for randomness).
- Legacy API shims that throw at runtime (expo-file-system root exports) are
  not options, so use the modern API the SDK ships.
- When the difference covers a whole component, express platform differences
  with file extensions (`TabBarBackground.tsx` + `TabBarBackground.ios.tsx`)
  rather than runtime `Platform.OS` branching.

## Accessibility (non-negotiable)

- Give every interactive element `accessibilityRole` and an
  `accessibilityLabel`, and add `accessibilityState` to stateful controls
  (e.g. `{ busy: isRecording }`).
- State is never conveyed by colour alone, so a colour-coded status also
  carries its text (see the "Flagged" label in `app/call.tsx`).
- Decorative emoji and images must not be the only carrier of meaning, and
  emoji used as bullet decoration are removed rather than labelled.
- The app is keyboard/D-pad navigable because it uses real focusable
  controls. Never break that with a View + onPress.

## Testing

- Tests run offline and stay offline.
- Assert behavior through the accessibility tree (`getByRole`,
  `getByText`) rather than implementation details.
- No snapshot-only tests. A snapshot nobody would review on change is dead
  weight, which is why the react-test-renderer snapshot was replaced by an
  on-screen assertion.
