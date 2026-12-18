# Fallout 76 record definitions

These files are unmodified xEdit sources used as structural references.

- Repository: https://github.com/TES5Edit/TES5Edit
- Commit: 063dd7521543617a84bfb998fe2664d6ed3aa59a
- Core/wbDefinitionsFO76.pas Git blob: bb9291f21342197a56045a8586374fb5278fb8ce
- Core/wbDefinitionsCommon.pas Git blob: babc72f79b408c8be1909afb4a1c7f5e6c6c0fb5
- License: see LICENSE.txt and the source file notices.

These definitions describe binary records and linked fields. They are not a complete specification of runtime behavior, current game data, gameplay calculations, or archive precedence. Some layouts depend on record version and shared xEdit helper code. Validate interpretations against the exact game build.

Relevant definitions include WEAP, ARMO, OMOD, AMMO, PROJ, EXPL, CURV, PERK, ENCH and MGEF. Use FO76Edit and fo76utils as independent decoders, and compare with controlled in-game observations. Actual ESM and BA2 data remain local to the player's installation.
