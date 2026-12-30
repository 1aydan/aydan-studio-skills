# Unreal UI

Read when building a HUD, menu, prompt or settings screen. Names checked against the 5.9 source and Lyra; *Advice*
marks practice, not an engine rule.

## Split of work
| Part | Holds |
|---|---|
| gameplay | state and change events; knows no widget |
| view model or C++ widget base | reads state, turns it into display values |
| Widget Blueprint (`WBP_`, Lyra uses `W_`) | layout, style, animation; the user edits this |
- No painted HUD: no `AHUD::DrawHUD`, no canvas text, no `NativePaint` for things a widget can show. Own painting
  (`NativePaint` or a Slate widget) is allowed for shapes that no widget or UI material can draw, after asking.
- No widget tree built in C++. C++ creates only the root and dynamic list entries.
- Bars, rings, cooldown sweeps and glows are UI materials on an `Image` with parameters.

## Widget Blueprint on a C++ base
```cpp
UCLASS(Abstract, meta = (DisableNativeTick))
class UHealthBarWidget : public UCommonUserWidget
{
	GENERATED_BODY()

protected:
	virtual void NativeOnInitialized() override;

	UPROPERTY(meta = (BindWidget))
	TObjectPtr<UProgressBar> HealthBar;

	UPROPERTY(Transient, meta = (BindWidgetAnimOptional))
	TObjectPtr<UWidgetAnimation> HitAnim;
};
```
- `BindWidget`: name and type must match, else the Blueprint does not compile. `BindWidgetOptional` for parts a skin
  may leave out. Bound animations (`BindWidgetAnim`) must be `Transient`.
- `NativeOnInitialized` runs once: bind buttons there. `NativeConstruct` / `NativeDestruct` run on every add and
  remove: subscribe to gameplay in the first and unsubscribe in the second.
- The bind list is the contract. Keep it small; the user may then rearrange the rest freely.
- No property bindings (function bound to a field): they are read each frame. Push values on change. They can be
  forbidden in Project Settings, Widget Designer, Property Binding Rule.

## CommonUI
Plugin `CommonUI`, off by default. Use it as soon as there is a menu, a gamepad or more than one screen.
- **Setup:** set `GameViewportClientClassName` to `CommonGameViewportClient` or a subclass, otherwise input routing
  does not work. Fill the Common Input settings (controller data, default click and back action). For Enhanced Input
  actions in the UI turn on "Enable Enhanced Input Support" there; it is off by default.
- **Screens** derive from `UCommonActivatableWidget`: activate and deactivate instead of show and hide.
- **Layers:** one root layout per local player with one `CommonActivatableWidgetStack` per layer, for example Game,
  GameMenu, Menu, Modal. The top widget of a stack is active; closing it returns to the one below. No own Z order
  numbers and no `AddToViewport` for each screen.
  - Lyra's `CommonGame` plugin has this ready (`UPrimaryGameLayout`, layers by tag, async push). It is not part of the
    engine: take the plugin over or build the small layout class yourself.
- **Input routing:** override `GetDesiredInputConfig`: `Menu`, `Game` or `All` plus mouse capture. Do not call
  `SetInputMode...` or `bShowMouseCursor` by hand beside it; the two fight each other. CommonUI does not restore the
  config after the last widget closes, so the HUD root is itself activatable and asks for `Game`.
- **Focus:** return a widget from `NativeGetDesiredFocusTarget` (Blueprint: Get Desired Focus Target) on every screen,
  else a gamepad has nothing to select.
- **Back:** `bIsBackHandler` on the screen. Key hints: `CommonActionWidget` and `CommonBoundActionBar` change icons
  with the device.
- **Styles** are assets: `CommonButtonStyle`, `CommonTextStyle`, `CommonBorderStyle`. Colors and fonts live there, not
  on each widget. One project button and text widget on top of `CommonButtonBase` and `CommonTextBlock`.
- Lists: `CommonListView` / `CommonTileView` with entry widgets: entries are reused, so reset all fields when an item
  is set.
- HUD parts from several features: extension points by tag (Lyra `UIExtension`), so the HUD does not list features.

## MVVM
Plugin `ModelViewViewModel`, beta, off by default. Good when several widgets show the same data or the user should
bind values without code.
- `UMVVMViewModelBase` subclass, one per topic (health, objective, inventory). Property:
  `UPROPERTY(BlueprintReadOnly, FieldNotify, Setter, Getter)`, set with `UE_MVVM_SET_PROPERTY_VALUE(Health, NewHealth)`.
  Computed values: `UFUNCTION(BlueprintPure, FieldNotify)` and `UE_MVVM_BROADCAST_FIELD_VALUE_CHANGED`.
- The view model subscribes to gameplay; the widget binds to it in the View Bindings panel, one way for display.
- How it reaches the widget: `Create Instance` (own data), `Global Viewmodel Collection` (one per game),
  `Property Path` or `Resolver` (from the player), `Manual` (list entries), `Context` (from a local provider).
- Never set execution mode `Tick`; `Auto` is right.
- Without the plugin: delegates and `BindWidget` do the same. Do not write an own binding framework.

## Settings
- Values: graphics in a `UGameUserSettings` subclass (Lyra `LyraSettingsLocal`), per player choices in a
  `ULocalPlayerSaveGame` (Lyra `LyraSettingsShared`), key bindings in `UEnhancedInputUserSettings` (turn on "Enable
  User Settings" in the Enhanced Input project settings).
- Screen: Lyra's **GameSettings** plugin. It is not in the engine; copy the plugin into the project (it needs only
  CommonUI). It gives a registry, value types, edit conditions, filter, change tracking with apply and cancel, and the
  list and detail widgets.
  - Subclass `UGameSettingRegistry`, build pages from `UGameSettingCollection`, and add `UGameSettingValueScalarDynamic`
    or `UGameSettingValueDiscreteDynamic` with getter and setter path. The look is Widget Blueprints.
- A handful of options: one activatable screen on `UGameUserSettings` is enough. No own config file parser.

## World and speed
- Health bars and prompts over actors: `UWidgetComponent` in screen space for a few. *Advice:* for dozens use one
  canvas widget that projects positions, as Lyra's indicator system does, or a mesh with a material per unit.
- Damage numbers: one Niagara system or pooled widgets; not one new widget component per hit.
- Put `meta = (DisableNativeTick)` on each own C++ base without `NativeTick`. The Blueprint compiler reads it only from
  the closest C++ class; without it the widget ticks. Collapse hidden parts.
- Invalidation box around parts that rarely change; retainer box only after profiling. Tools: Widget Reflector,
  `stat slate`.
- Player text is `FText`. Test at 16:9, 21:9 and on 1080p and 4K with the DPI curve and safe zone.

## Move a painted HUD step by step
1. List every painted element: data source, when shown, layer, input. Take one screenshot per state.
2. Create the empty root layout and layers and show it over the old HUD.
3. Pull the data out: events or view models for what the painter reads now. The old painter reads them as well.
4. Move one element per step: C++ base, Widget Blueprint, compare with the screenshot, then delete its paint code in
   the same step. Never leave both drawing.
5. Order: passive display (health, resources), lists and markers, prompts, then menus with input.
6. Move input last: replace manual mouse and input mode calls with the input config of the screens.
7. Delete the painter and its helpers, then search for leftover draw calls and hard coded positions.
