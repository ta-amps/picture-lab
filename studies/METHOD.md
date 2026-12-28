# How to turn an idea into a scene test

Start by writing down the defect in one frame and the behavior you want over the next few frames. “Make it look real” leaves the renderer free to change the light, the camera and the geometry at the same time. “Keep the Q legible as the sign crosses the screen” gives you a test.

## The sign that got worse

The selected [Switchyard settings](https://github.com/ta-amps/aftershift-cutroom/blob/main/portrait/SWITCHYARD.md) improved the held-out score. A second edge still appeared on the lettering. I rendered frames 374 through 378 at 1920 × 1080 with three settings of the local shutter control. The bundle digest, GPU, scene, frame numbers and all other recipe values matched. Each row below is the same crop of frame 376.

![WEST QUAY at shutter 0, 0.075 and 0.15 from top to bottom](examples/shutter.png)

| Row | Shutter | What I see |
| --- | ---: | --- |
| Top | 0 | Single edges around the Q and the arrow |
| Middle | 0.075 | A faint second edge on the Q |
| Bottom | 0.15 | Several distinct edges on the letters and arrow |

For a readable sign I would choose the top row. The three-sample shutter combines the current image with two nearby times. A fast-moving sign can travel several pixels between samples. Check a full-speed pass before adopting zero shutter for the whole shot. For a follow-up, compare more time samples at fixed exposure and check the wheels in a different view. These are renderer controls, without a direct conversion to camera shutter speed.

## A reference for each kind of question

| Question | Hold fixed | Measure or inspect | Deliberately break it |
| --- | --- | --- | --- |
| Does the camera match? | Object coordinates, camera matrices, resolution and aspect | Project eight landmarks and report median and worst pixel error, then check a second angle | Shift the principal point |
| Did the geometry improve? | Lens and neutral lighting | Compare silhouette masks, wheel centers, panel spacing and contact shadows | Hide all textures |
| Does the material read correctly? | Mesh, light size, exposure and camera | Check highlight width, reflection motion and roughness at three angles | Rotate the light and move to grazing incidence |
| Does the texture hold up? | UV scale, mip selection and output resolution | Inspect repeats, seams, normal direction and distant shimmer | Move the camera slowly over a seam |
| Is the animation coherent? | Time step, input tape and seed | Compare adjacent luminance changes to the dense pair, check contact drift and watch at speed | Duplicate a moving frame or remove a key |
| Is the game deterministic? | Controls, course, seed and simulation rate | Compare gate order, points and final state at multiple presentation rates | Rewind before a gate and replay |
| Does the graph behave correctly? | Node types, units, dependency list and version | Compare an incremental rebuild to a full rebuild, count changed outputs and invalidated nodes | Change one upstream input, bypass a node, then introduce a cycle |
| Is it fast enough? | Device, power mode, resolution and warmup | Record CPU and GPU p50, p95 and p99 frame times, memory and missed frames | Use the busiest scene for several minutes |

A 60 fps target leaves about 16.67 ms per displayed frame. At 120 fps the interval is 8.33 ms. Set an explicit allowance for non-render work and keep dropped frames visible. Offline films need independent seconds-per-frame and storage budgets. For a stylized shot, set a visual goal such as silhouette separation or the shape of one highlight. Pixel agreement only makes sense between aligned views.

## A weekly routine

1. **Collect three leads.** One from a primary technical source, one from a visible defect in the work and one from a viewer's question. Save source, version, date, rights, affected subsystem and a prediction. Explore an unfamiliar field once per cycle.
2. **Choose one experiment.** Rank by how often the problem appears, its impact and how cheaply it can be disproved. Write down the acceptance and failure conditions first. Reserve a second camera and a new seed before tuning.
3. **Run a control and two variants.** Start with the cheapest diagnostic pass. Alternate run order, repeat timings and retain the worst example. If multiple changes matter, run a two-by-two interaction test for the most likely pair.
4. **Review blind.** Randomize the A and B labels. View at full resolution, at phone size and in motion. Include a deliberately bad example to check that the test catches the intended failure. Rotate the final test set after using it to guide a change.
5. **Keep the evidence.** Store the before and after, the input digest, the exact renderer revision, the measured cost, the decision and a rollback command. Connect the experiment to the part it changes and the scenes that depend on it. Keep failed trials searchable.
6. **Share one finding.** Show the visible problem, the one change and the result. Compare completion, saves, useful questions and follows per 1,000 views at the same age on the same platform. Treat a single post as a lead for the next experiment.

## Sources worth checking

- The [SIGGRAPH real-time rendering course archive](https://advances.realtimerendering.com/) collects game rendering techniques. Start with one visual problem the paper or talk claims to solve.
- [MaterialX standard nodes](https://github.com/AcademySoftwareFoundation/MaterialX/blob/main/documents/Specification/MaterialX.StandardNodes.md) give a vocabulary for recording how material values flow between nodes. Test a small network across two renderers.
- [Khronos glTF samples](https://github.com/KhronosGroup/glTF-Sample-Assets) provide comparison assets for individual format features. Check each asset’s credit and license before redistribution.
- [Three.js WebGPU](https://threejs.org/manual/pages/webgpurenderer) documents the rendering backends. Record the actual backend used in each run. [Apple’s Metal tools](https://developer.apple.com/metal/tools/) support frame inspection and profiling for Metal applications.
- [FLIP](https://github.com/NVlabs/flip) can help locate visible differences between aligned images. Inspect the corresponding area in motion before judging the result. The supplied dashboard uses SSIM and temporal error.

## A reusable experiment record

```text
Problem and exact frame
Reference source, rights and intended visual quality
Scene, camera, device, renderer revision and seed
Hypothesis and a result that would disprove it
One variable and tested values
Locked controls and held-out test cases
Required gain, maximum cost and stop conditions
Before and after, worst observed defect and repeat timings
Decision, remaining uncertainty and next discriminating test
Affected nodes, dependent scenes and rollback command
```
