# 溪流村庄 V5 / Creek Village V5

一次购买，下载并完整解压这一个 ZIP。
**先打开 `Blender/Creek_Village_V5_Grass_Shadow_Fixed.blend`。**
建议使用 Blender 5.1.2 或兼容更新版本。无需插件或另外下载贴图：
检查未发现外部库、图片纹理或字体依赖。
打开时间线可播放源工程的水车和程序水流，范围 1–96 帧，24 fps。

## 包内文件

- `Blender/`：用户指定的 V5 阴影修复版原始 .blend，字节未改动。
- `GLB/Creek_Village_V5_Static.glb`：静态布景和网页预览用 Y-up glTF 2.0。
- `Renders/`：本次源文件实际渲染的全景、桥头与水车 PNG（1600×1000）。
- `Verification/`：这份源文件的读取、依赖、几何、材质和 GLB 解析记录。
- `MODEL_LICENSE.txt`、`PROVENANCE/`：商业使用条款及来源记录。
- `CONTENTS.json`、`CHECKSUMS.sha256`：内容清单及文件校验。

## 场景与兼容范围

这是约 110×100 米的独立溪谷村庄，包含房屋、水车、木桥、溪流、地形、树和分层草丛。
19,630 个网格对象、1,665 个共享网格数据块是 Blender 组件统计，不是独立模型种类数。
完整布景约 6,997,458 个呈现三角面、48 种源材质；没有减面或自动 LOD 版本。
静态 GLB 合批并共享实例降低绘制开销，几何数量没有减少，载入软件需支持 EXT_mesh_gpu_instancing。
26 种程序色带材质采用实际源色带中点及原 Principled 粗糙度/金属度作为静态 PBR 快照；
树、草和地形保留原顶点颜色。源程序水面、凹凸细节、修改器和光照不会跨渲染器逐像素一致。
GLB 导出基础几何；Blender 的倒角、加权法线修改器与水流动画完整保留在源工程。

已完成 Blender 5.1.2 加载、真实 Cycles 静帧渲染、动画值抽样与 Three.js GLTFLoader 解析。
未进行 Godot、Unity、Unreal、游戏碰撞或目标设备帧率验收。
阴影修复是 Blender 源工程的设置，其他渲染器需要自行配置光照。

## English

Extract this one complete archive. Start with
**`Blender/Creek_Village_V5_Grass_Shadow_Fixed.blend`** in Blender 5.1.2 or a compatible newer version.
No plug-in or separate texture download is required: no linked libraries, image textures or fonts are used.
The original editable scene and its animated waterwheel and procedural water are retained.
Play frames 1–96 at 24 fps in Blender.

The independent creek-village setting is approximately 110×100 metres. The 19,630 mesh objects
and 1,665 shared mesh datablocks are technical components, not independent model design counts.
The complete scene represents 6,997,458 triangles and 48 source materials.

`GLB/Creek_Village_V5_Static.glb` is a static Y-up preview with global instancing and batching.
It requires EXT_mesh_gpu_instancing and has no geometry decimation or automatic LOD.
Twenty-six procedural color-ramp materials use faithful material-specific static PBR snapshots
from source ramp midpoints and Principled roughness/metallic. Tree, grass and terrain vertex colors are retained.
Procedural water, bump detail, source modifiers, lighting and animations do not transfer identically to glTF.
The GLB uses base geometry; source bevel and weighted-normal modifiers remain editable in Blender.

`Renders/` contains actual 1600×1000 Cycles renders of the supplied source. Verification covers
Blender loading, dependency inspection, renders, animation value samples and Three.js GLTFLoader parsing.
No Godot, Unity, Unreal, collision, automatic-LOD or target-device frame-rate acceptance is claimed.
The source shadow fix is specific to Blender settings; other renderers require their own lighting setup.
See MODEL_LICENSE.txt for commercial-use terms and CONTENTS.json for file hashes.
