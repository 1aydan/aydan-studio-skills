# Character (humanoids, creatures, mascots, robots, toy figures)

Anything that will be RIGGED and ANIMATED, or could be later. Topology serves deformation first, silhouette second,
surface detail third. This skill builds the mesh in its bind pose and measures the joints; the Senior Animator skill
(`senior-animator`, installed next to this one) makes the skeleton, weights, face bones and clips from that.

## Ask first (intake, in addition to style / textures)
- **Bind pose: T-pose or A-pose** (header "Pose"). Recommend **A-pose** (upper arm about 40 deg from vertical, slight elbow bend) for
  shoulder deformation quality and modern engine skeletons (UE5 Manny/Quinn are A-pose); **T-pose** when the concept
  sheet, the existing skeleton, or a retarget pipeline expects it (UE4 mannequin, many mocap libraries).
  Build the arm angle as a PARAMETER in build.py (`ARM_DOWN_DEG`): model and concept-compare in the concept's pose,
  then set the requested bind pose - so the silhouette check stays exact and the pose is a one-line change.
- Skin that bends (`deforming=True`) vs stiff segmented parts (robots, toys, armour - each part follows one bone). Rigid parts are faster and deform perfectly for mechanical / wooden characters.
- Real height (concepts carry no scale): human 1.75-1.85 m, child 1.2 m, dwarf 1.3 m, giant 3-4 m, pet 0.3-0.6 m.
- Does the face ever move, even just a blink? Any character with eyes and a mouth: say yes unless the user says no, and
  build the parts under "Face". A face added after the mesh is done means building the head again.

## Proportions (in heads; 1 head = head height)
- Realistic adult 7.5-8 heads; heroic 8-8.5; stylized game 5-7; cartoon / chibi 2-4; toy nutcracker / figurine 4-6.
- Crotch at ~half the height (realistic), lower on stylized/cartoon (shorter legs read cute, longer legs heroic).
- Shoulder width ~2 heads (male), wrists at crotch level with arms down, elbows at the navel / belt line.
- Measure the concept instead of using these whenever a concept exists (`concept_match.band()` / `color_regions()`).

## Construction
- Model ONE half on the asset's +X side and mirror (`mirror(ob, 'X')`); character faces -Y, centred on X = 0, feet
  on z = 0. Keep centre-line verts exactly on X = 0 (QA symmetry in `inspect_model.analyze`).
- Order: blockout from primitives (head, torso, pelvis, limbs as cylinders/lathe) -> check proportions against the
  concept -> merge into a clean base mesh (deforming) or keep parts (rigid) -> secondary forms (clothing layers, armour)
  -> tertiary (buttons, straps, trims) as separate small parts that follow one bone.
- Clothing is modelled ON the body with real thickness; delete hidden body under tight clothing for games (saves
  tris, avoids poke-through) but keep it where clothing can move away.
- Hands: 4-5 fingers, slightly curled and spread, thumb at ~45 deg; mittens/gloves for stylized and toy characters.
  Feet: flat sole on z = 0, toe spring for boots.

## Topology for deformation (deforming meshes)
- All quads on the skin; triangles only in hidden or rigid spots. Poles (5-edge) away from joints.
- Limbs and fingers are tubes with rings ACROSS the joint: 3 at elbow, knee, wrist, ankle and knuckle (one on the joint, one on
  each side about half a limb thickness away), 5 at shoulder and hip. Edge flow follows muscles on realistic characters.
- `soft_bake.retopo()` ignores joints and is too coarse for fingers and faces: never use it for a part that bends.
- Clothes over a joint get their rings at the same places as the skin below. Thin cloth: same diagonals on both sides.
- One-piece bodies: vertex groups `region_arm`, `region_hand`, `region_leg`, `region_foot`, `region_head`, soft where they meet, both sides in one
  group, no other names; the rest is trunk. Bodies in pieces are named `Arm_L`, `Hand_L`, `Leg_L`, `Foot_L`, `Head`, `Torso`.
- Clothes that follow the skin below are listed in the handoff's `clothes` (`'Sleeve_?': 'arm'`). Stiff armour stays a part of its own: fused to skin it stretches at joints.
- Even quad size; denser where it bends or the silhouette curves; lighter on flat back/thighs.
- Close what is only seen when it moves: under a skirt, inside sleeves and cuffs, behind the ears, the sole.
- Rigid parts (toys, robots): each part closed, no shared verts, pivot at the joint it rotates around, small gaps or
  overlaps at joints that survive rotation (ball joints, sleeves overlapping cuffs).

## Face (every character whose face moves)
- Eyeballs: round, closed parts of their own (`Eye_L`, `Eye_R`), never welded to the lids. A flattened or painted-on eye cannot
  look around, and nothing can close over it.
- Lids follow the ball 3-6% outside it. Either part of the head, with 3 or more rings above the edge and enough skin over
  the ball to reach the lower lid, or stiff shells of their own (`Lid_L`) that go on behind the brow. Good for crowds and
  round cartoon eyes, because they always close.
- Mouth: lips parted by a real gap between two edges, rings around them, corners with their own points, and a closed bag behind
  the lips so nobody looks into the head. Upper teeth, lower teeth and tongue are separate parts (`Teeth_Up`, `Teeth_Low`, `Tongue`).
- A big nose or ears: rings along them, so they can swing.
- Measure for the handoff: eye centre and radius, middle of both lid edges, brow ends, lip line to the corner, jaw hinge
  (below and in front of the ear), chin. For a full face set also nose root and tip, tongue, middle of the cheek.

## Budgets (tris)
- Mobile 3-8k, stylized/indie game 8-25k, AAA hero 40-100k (+ LODs), crowd NPC 5-15k, cartoon 5-20k, low poly 500-3k.
- Hair: cards (game) or ribbons; count separately (often +20-50%).

## UV and textures
- One texture set for body (+ separate sets for head/hair on hero characters). Face gets 1.5-2x texel density.
- Seams hidden: inside arms/legs, under hair, along clothing seams, under the jaw; symmetrical halves may stack UVs
  (`allow_uv_overlap` in the brief) only when no unique detail is baked (no AO/asymmetric paint).
- Toy / painted-wood look: flat materials per region + baked AO and edge highlights; no noise.

## Handoff (SKILL.md section 10, `handoff.py`)
- Bind pose as requested, at world origin, scale 1, facing -Y.
- Joints come from the concept and the model, in the MIDDLE of the limb, left side and centre line. A stiff part can only
  follow ONE bone: split parts where they must bend (elbow, knee, jaw) or accept one-piece limbs (wooden toys).
- Name what is stiff and what it belongs to, and what is loose (hair, tails, plumes, capes, ears) with its root and tip.
- The animator may send a list back (`from_animator.md`: missing rings, welded eyes). Fix the mesh, run the final review and
  handoff.py again. The static SM_ export is a reference; SK_<Name>.fbx and the clips are the animator's.

## Review checklist
- Front/side/back silhouette vs concept (`review(concept={...})`), proportions in heads, symmetry.
- Close-ups: face, hands, feet, plus back, underside and inside of the mouth. Wire render on joints (enough rings?). Scale next to `scale_ref='human'`.
- Pose the arm parameter to the bind pose and re-render (shoulders must not collapse or intersect the torso).
