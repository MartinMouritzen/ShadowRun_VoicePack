# One character voice for dialogue and barks

The Voice Lab now uses picks.json for every character voice, including fixed barks, narration, bark-only profiles and actor-qualified runtime barks. Both separate bark casting controls are removed. Recasting or clearing a character applies to its barks immediately. Legacy bark casting endpoints are retired, and generation rejects a stale or different bark voice before contacting a provider.

The batch generator, named retake tool and reviewed bark-job builder use the same character ownership resolver. Normalized names, reviewed character IDs, merges and exact runtime candidates remain intact. Dialogue line overrides and dialogue audition voices are unchanged. Identity splitting no longer propagates obsolete bark voice overrides.

Existing normal cast choices took priority. Existing bark-only casting was moved into normal character picks where needed. The old maps and any conflicting historical overrides were archived in migration-originals; historical audio remains available. Hong Kong had two different legacy speaker assignments: Mage and Rapid Response Tsang Enforcer. Mage’s existing Wei Zhang recording was reused as the keeper, with all three earlier takes retained. No paid generation was needed.

Validation: 19 regression tests passed. Browser checks verified 485 Hong Kong, 360 Dead Man’s Switch and 316 Dragonfall bark rows use normal casting. Mock generation verified Gaichû and Gobbet’s separate Qi runtime keys and Mage’s effective Cantonese script. Browser recast/clear behavior passed with no JavaScript errors or real test writes. The real pack encoder/runtime-index test passed. The selected Mage take was verified in the local Hong Kong pack and normal local synchronization completed. Hong Kong has zero remaining selected bark takes that differ from their resolved character’s current voice; this is not a claim of full game voice coverage.

Details: migration.json, browser-validation.json, validation.json and hk-reused-take.json.
