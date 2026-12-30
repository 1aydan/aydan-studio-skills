# Unreal content: classes, assets, folders, names

Read when creating, moving, naming or scripting assets, or splitting a feature between C++ and Blueprint. Names
checked against the 5.9 source and Lyra; *Advice* marks practice, not an engine rule.

## C++, Blueprint or data asset
| Goes to | What |
|---|---|
| C++ class | rules, state, replication, math, interfaces, the variables and events a designer needs |
| Blueprint subclass | components with meshes and offsets, component layout, cosmetic events, one-off level logic |
| Data asset | everything that differs between items of one kind: numbers, references, names, tags |
| Curve or data table | values by level; many equal rows |
- **All three exist:** the actor class is one Blueprint per *behaviour or layout*, the data asset one per *variant*.
  The Blueprint does not repeat numbers of the data asset, and the data asset holds no logic.
- One value has one home. If the actor default and the data asset both hold it, delete it from the actor.
- Ten enemies that differ in mesh and numbers: one C++ class, one Blueprint, ten data assets. One that moves in another
  way: a Blueprint subclass. A new C++ class only for a new rule.
- A data asset has no inheritance between assets. If variants inherit values from each other, the engine recommends
  data-only Blueprints.
- Everything the user may want to look at or place is an asset with a preview, not built in `BeginPlay` from code.

## Spawning with data
Order for a spawned actor: constructor, native components registered, construction script, `OnConstruction`,
`PreInitializeComponents`, `PostInitializeComponents`, `BeginPlay`.
```cpp
AEnemy* Enemy = World->SpawnActorDeferred<AEnemy>(Definition->ActorClass, SpawnTransform);
if (Enemy)
{
	Enemy->SetDefinition(Definition);
	Enemy->FinishSpawning(SpawnTransform);
}
```
- Between the two calls no construction script has run: set data only, do not use Blueprint-created components.
- Apply data (mesh, sizes) in `OnConstruction`, so it also shows in the editor; it reruns there on every change and must
  give the same result each time. Start gameplay in `BeginPlay`.
- Actors loaded with a level do not run `OnConstruction` in a cooked build; uncooked runs may. Never rely on it for the
  runtime setup of placed actors.
- Replicated actor: replicate the data asset pointer and apply it in the OnRep too.
- In `SpawnActor` without deferral the definition arrives after `BeginPlay`; that is the usual cause of "default mesh
  for one frame" and wrong start health.

## References, Asset Manager, cooking
- Hard reference (`TObjectPtr`, `TSubclassOf`) for what is always needed with the owner. Soft
  (`TSoftObjectPtr`, `TSoftClassPtr`) for lists, optional looks and anything a menu or spawner only may show.
- Load with `UAssetManager::GetStreamableManager().RequestAsyncLoad` and keep the handle while you need the asset.
  `LoadSynchronous` only behind a loading screen.
- `UPrimaryDataAsset` gives an id; register its type in Project Settings, Asset Manager with folder and cook rule. Then
  find all with `GetPrimaryAssetIdList`, load with `LoadPrimaryAsset` and bundles (`meta = (AssetBundles = "Game")`).
  No hand-written list of all enemies or items.
- **Cooking follows references.** Soft references in saved properties are cooked. A path built from strings is not seen,
  so it works in the editor and is missing in the build. Give it cook rule `AlwaysCook`, a `PrimaryAssetLabel`, or a real
  reference. Test in a cooked build.
- **Keep no pointer or reference to an element of an array in a data asset** (`&Asset->Entries[2]`). The array moves when
  it grows, is edited or the asset is reloaded, and the pointer dangles. Keep the asset pointer and an index, tag or name,
  or copy the struct.
- Treat data assets as read-only at runtime. A change stays for the session and, in the editor, may get saved.
- Validate: override `IsDataValid`; plugin `DataValidation` is on by default.

## Assets made by script
Python (`PythonScriptPlugin`) and `EditorAssetLibrary` (`EditorScriptingUtilities`) are both off by default and beta.
- **Never overwrite hand edits.** Check with `does_asset_exist`; if the asset is there, load it and set only the
  properties the script owns, or skip it. No delete and recreate: that also breaks references.
- `IAssetTools::CreateAsset` on an existing name asks the user; unattended it returns null. Do not pass
  `bOverwriteExisting`.
- *Advice:* mark generated assets with a metadata tag (`set_metadata_tag`) and a hash of the written values. If the
  values differ from the hash, the user edited it: report it and leave it.
- Separate the source: generated base (material, parent Blueprint, data table), hand edited child (instance, child
  Blueprint). The script writes only the base.
- Reimport from a source file keeps the asset; import under the same name and path.
- Save with `save_asset`, print created, changed and skipped. A second run must change nothing.
- A graph (material, Niagara, Animation Blueprint, widget layout) is made once and then belongs to the user.

## Folders by subject
Sort by game subject, not by file type at the top. *Advice*, unless the project has its own scheme:
```
/Game/<Project>/
  Characters/<Name>/        Blueprint and data at the root, below it only what exists:
    Meshes  Materials  Animations/BlendSpaces  Animations/Sequences  Animations/Montages  VFX  Audio  AI  Data
  Characters/Shared/        skeleton, common clips, template graphs
  Enemies/<Family>/<Name>/  same inner folders; Enemies/<Family>/Shared for the family
  Weapons/<Name>/  Abilities/<Name>/
  World/<Kit>/              modular meshes, materials, props of one biome or building kit
  UI/<Screen>/  UI/Shared/
  Core/                     game mode, input, tags, global data
  Levels/<Level>/
  Dev/<Person or topic>/    tests; nothing in the game refers to it, set to never cook
```
- Material, texture and sound that only one subject uses stays with the subject. It moves to `Shared` at the second use.
- Large optional parts: Game Feature plugins (beta) with their own content.

## Names
`Prefix_Subject_Detail_Variant`. The project's scheme wins; one prefix per type. Epic's naming page and Lyra differ in
places (Niagara `FXS_` or `NS_`, widget `WBP_` or `W_`); default for new projects:
| Asset | Prefix | Asset | Prefix |
|---|---|---|---|
| Blueprint | `BP_` | Skeletal / static mesh | `SK_` / `SM_` |
| Actor component BP | `AC_` | Skeleton / physics asset | `SKEL_` / `PHYS_` |
| Interface | `BI_` | Material / instance / function | `M_` / `MI_` / `MF_` |
| Widget | `WBP_` | Parameter collection | `MPC_` |
| Enum / struct | `E_` / `F_` | Post process material | `PP_` |
| Data asset / table | `DA_` / `DT_` | Texture (suffix `_D`, `_N`, `_ORM`) | `T_` |
| Curve table / curve | `CT_` / `Curve_` | Physical material | `PM_` |
| Animation Blueprint | `ABP_` | Niagara system / emitter | `NS_` / `NE_` |
| Anim layer interface | `ALI_` | Camera shake | `CS_` |
| Sequence / montage | `AS_` / `AM_` | MetaSound source / graph | `MSS_` / `MS_` |
| Blend space / aim offset | `BS_` / `AO_` | Sound wave / cue | `S_` / `SC_` |
| Control Rig | `CR_` | Attenuation / concurrency | `ATT_` / `SCON_` |
| IK rig / retargeter | `IK_` / `RTG_` | StateTree / its task | `ST_` / `STT_` |
| Gameplay ability | `GA_` | Behavior Tree / Blackboard | `BT_` / `BB_` |
| Gameplay effect | `GE_` | Environment query | `EQS_` |
| Gameplay cue | `GC_` / `GCN_` / `GCNL_` | Input action / context | `IA_` / `IMC_` |
| Level sequence | `LS_` | Level | `L_` |

## Moving and renaming
- Move inside the editor or with `rename_asset` / `rename_directory`: never move `.uasset` files in the file system.
- A move leaves a **redirector** while something still points to the old path. Afterwards: Update Redirector References on
  the folder, or `-run=ResavePackages -fixupredirects`. Save the referencing assets and commit all in one step.
- Check before: Reference Viewer, code and ini files with the old path, Asset Manager folders, cue paths. Redirector
  fixup repairs assets, not strings in code and ini files.
- C++ rename: `[CoreRedirects]` in `DefaultEngine.ini` (`ClassRedirects`, `PropertyRedirects`, `StructRedirects`). Keep
  the entry until all assets are saved again.
- One subject per commit, open one map and cook once after it. Delete only what the Reference Viewer shows unused, and
  ask the user first.
