# ADR-0002: Upgrade the Expo frontend to SDK 58 and Node 26

Date: 2026-12-23
Status: Accepted
Supersedes: docs/adr/0001-expo-sdk-57-upgrade.md (the SDK 57 baseline; its expo-audio migration and dead-dependency cleanup remain in effect)
Related: Dependabot alerts on the frontend transitive tree (plist, semver, minimatch, decode-uri-component)

## Context

The frontend was left on Expo SDK 57 (expo 57.0.24, expo-router 57.0.22,
React Native 0.86.3, React 19.2.3, jest-expo 57, Jest 29) after ADR-0001.
SDK 58 is the current stable release (expo 58.1.4, expo-router 58.1.1; SDK
59 is next), and the project toolchain is Node 26.15.1 "Lithium" LTS with
npm 11.10.1; expo 58.1.4 accepts Node ^26. SDK 58 also moves React Native
to 0.88 and React to 19.3, which changes some public TypeScript types and
removes the vendored React Navigation deep-import paths that HapticTab used
under SDK 57. A fresh lockfile is also the cleanest way to clear the
remaining Dependabot alerts on the frontend transitive tree.

## Decision

1. **Upgrade in one pass to SDK 58** with the documented flow
   (`expo@^58.0.0`, `npx expo install --fix`, then a fresh lockfile from
   `npm install`; verified with `npx expo install --check` and
   `npx expo-doctor@latest`). Final resolved versions:
   - expo 58.1.4, expo-router 58.1.1, jest-expo 58.0.17
   - react 19.3.0, react-dom 19.3.0, react-native 0.88.2,
     @types/react 19.3.4 (~19.3.0)
   - @expo/metro-runtime 58.0.19, expo-asset 58.0.21, expo-audio 58.0.12,
     expo-blur 58.0.7, expo-constants 58.0.16, expo-crypto 58.0.9,
     expo-file-system 58.0.18, expo-font 58.0.12, expo-haptics 58.0.8,
     expo-linking 58.0.17, expo-splash-screen 58.0.15
   - react-native-reanimated 4.7.1, react-native-worklets 0.13.3,
     react-native-gesture-handler 3.3.0, react-native-safe-area-context
     5.11.1, react-native-screens 4.31.0, react-native-webview 14.0.1,
     react-native-web 0.21.4 (kept on the 0.21 line, not 0.22)
   - jest 30.5.2, @types/jest 30.0.0, @testing-library/react-native 14.1.1,
     knip 6.57.0, typescript 6.0.3 (expo template TS 6 line; TS 7 out of
     scope), @expo/vector-icons 15.1.1
2. **Code migrations (no UX changes).**
   - `components/HapticTab.tsx`: replace the removed SDK 57 deep imports
     `expo-router/build/react-navigation/{bottom-tabs,elements}` with the
     supported `PlatformPressable` export from `expo-router/react-navigation`,
     and derive the props type with
     `React.ComponentProps<typeof PlatformPressable>` instead of the old
     `BottomTabBarButtonProps` deep import.
   - `app/(tabs)/_layout.tsx`: RN 0.88 types the `tabBarIcon` callback's
     `color` as `ColorValue` (including `number | null`), while Ionicons
     accepts `string | NativeColorValue`; our tint colors are hex strings,
     so cast the callback color to `string` at the three call sites.
3. **Add scoped npm overrides for transitive alerts** in `package.json`:
   ```json
   "overrides": {
     "plist": "^5.0.1",
     "minimatch@>=7.0.0 <=11.0.7": "^11.0.21",
     "glob@>=9.0.0 <=14.0.5": "^14.0.9"
   }
   ```
   Resolved: plist 5.2.2 (via xcode/simple-plist), minimatch 11.0.21 for
   vulnerable ranges while legacy consumers keep minimatch 3.1.5, and glob
   14.0.9 for the Jest/test-exclude range while legacy glob 7.2.3 stays
   untouched. Fresh resolution already clears the other targets: semver is
   6.3.2/7.8.6 and decode-uri-component is absent. `npm audit --omit=dev`
   reports **0 vulnerabilities**.

## Alternatives considered

- **Stay on SDK 57 and patch transitive alerts one by one.** Rejected: the
  SDK pins its dependency table, and the HapticTab import path is already
  superseded by the supported SDK 58 subpath.
- **Global minimatch/glob overrides.** Rejected: forcing minimatch 11 or
  glob 14 onto glob 7 / test-exclude 6 risks the legacy callable API;
  version-scoped overrides leave those untouched while fixing vulnerable
  versions.
- **Override parse5 to clear the dev-only audit residual.** Rejected for
  now: the 4 high-severity entries in full `npm audit` are dev-only
  (`jest-environment-jsdom`/`jsdom` 26 -> parse5 7.3.0; patched parse5 is
  8.1.1, outside jsdom's `^7.3.0` range) and would need an untested major
  override outside the production dependency surface.

## Consequences

- Verification run on Node 26.15.1 / npm 11.10.1: `npm ci` succeeds from the
  fresh lockfile; `npx expo-doctor@latest` passes 20/20 checks;
  `npx expo install --check` reports dependencies up to date;
  `npx tsc --noEmit` passes; `npx jest --ci` passes (1 suite, 1 test, also
  passes with coverage); `npx knip --no-progress` passes;
  `npx expo export --platform web --clear` exports 16 web bundles and 15
  static routes. plist round-trip was smoke-tested with plist build/parse.
- **Not covered on web:** native iOS 26 visual behavior (including the
  Liquid Glass tab bar/BlurView appearance), haptic feedback, microphone
  permissions and chunked recording need a device/simulator smoke test.
  The plist override also needs a real native prebuild/EAS build check
  (iOS prebuild cannot run on this Windows machine).
- Root CI (`.github/workflows/ci.yml`) and root docs are intentionally
  untouched by this ADR's change set; on the integration branch CI is already
  updated to Node 26 and the `Frontend (Expo SDK 58)` job, so no follow-up
  is needed.
- Older frontend tooling that still expects SDK 57 types or the removed
  `expo-router/build/react-navigation/*` imports must use the supported
  `expo-router/react-navigation` path.