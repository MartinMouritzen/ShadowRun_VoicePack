# Hong Kong runtime setup — ready for testing

Installed and checked 2026-09-06 at the user's request.

- Installed **BepInEx 5.4.23.2, Windows x86**, matching the plugin's build reference and the loader already working with Dead Man's Switch and Dragonfall.
- Downloaded the [official release archive](https://github.com/BepInEx/BepInEx/releases/tag/v5.4.23.2) and verified that every bundled loader file matched it byte for byte. Archive SHA-256: `7dd51193587a86c11a58530aeeb4789b15763cc6cf2c55e71785cef4ef214253`.
- Installed Doorstop and preconfigured the Unity 4 entrypoint as `UnityEngine.dll / Camera / .cctor`. Hong Kong's executable is 32-bit and the startup log identifies Unity 4.6.2.
- Preserved the current voice pack and plugin; added the in-game voice-settings panel artwork. Voice volume is 1, with dialogue, inspections, barks and loading narration enabled.
- Started Hong Kong through Steam app 346940. BepInEx loaded **SRR AI Voices 1.9.1**, which loaded **19,880 voice-pack index entries**. Dialogue hooks, 10/10 floating-text methods, 35/35 tutorial methods, load-screen/ending hooks and voice settings initialized successfully.
- The plugin logged **“SRR AI Voices ready.”** and **“audio pipeline warmed up.”** No BepInEx errors or voice load/decode failures appeared. Harmony emitted its existing compatibility warning about Unity 4 lacking `Application.isBatchMode`; plugin initialization and audio warm-up completed afterward.
- The installed index matches the validated built pack. The running game reached the main menu and was left there for the user's test.

Load a save or start a new game normally. Voice controls are available in the game's Options/Escape panels. The log is `BepInEx/LogOutput.log` in the Hong Kong installation and records played/missing line keys.

Voice Lab's **Game coverage** page now shows **Playback files installed**. The four unresolved source lines and two unconfigured player-character bark cases remain documented there. Startup and the silent audio warm-up are verified; a full gameplay listening test has not been performed.

The exact installed files, their initial hashes, and startup log evidence are recorded in [HK_RUNTIME_SETUP_2026-09-06.json](HK_RUNTIME_SETUP_2026-09-06.json).
