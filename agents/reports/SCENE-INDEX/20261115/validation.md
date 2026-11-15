# Scene registry completion

15.11.2026. Updated scenes/scenes.yml for all recording directories beneath
/Volumes/DRIVE-N-GO/rosbags. Added52entries, bringing the registry to62scene aliases
and172resolved MCAP files. All34countscen1 recording directories are included.

Preserved all10existing entries, descriptions, aliases and paths. The existing
scene2.1/scene2.2 aliases still reference local scen2 copies; checked that their
MCAP basenames and sizes match the drive copies before treating those folders
as already represented. This is an inventory equivalence check, not a hash check.
New descriptions only identify recording names and MCAP counts, without inferred
traffic-situation labels. Empty scen1/scen3/scen6 directories were not registered.

Checks actually performed using installed dl Python with PYTHONPATH=src:
- Parsed YAML and verified unique aliases, exact folder coverage and62entries.
- Compared the first10parsed records to the pre-edit snapshot: unchanged.
- Called existing load_scene(alias, config_path) for every registered alias;
  every path exists and resolves to MCAP files, total172.
- git diff --check -- scenes/scenes.yml passes.

No bags decoded, no data modified, no production-code changes or new tests.
Snapshot: /private/tmp/scenes-before-all-20261115.yml.

## Follow-up: unify drive-root paths

User explicitly requested continuing the registry for all scenes under the drive
root. A fresh inventory found no further missing recording folders:62entries
already cover all nonempty scene folders. Repointed existing scene2.1/scene2.2
aliases from the local scen2 copies to matching /Volumes/DRIVE-N-GO/rosbags/scen2
folders, after rechecking equal MCAP basenames and file sizes. All aliases and
descriptions unchanged. Every registry path now lies under the requested drive
root; exact one-to-one folder coverage, unique aliases and all172MCAP paths were
validated through load_scene. No empty folders registered, no duplicate aliases.
