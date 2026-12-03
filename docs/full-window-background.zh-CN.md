# Arke 全窗口背景：源码分析与修改说明

## 本次分析的版本

- 上游：`Koimsurai/Arke`。
- 源码版本：`0.11.1`，提交 `4103988`，获取于 2026-12-03。
- 本地分支：`codex/full-window-background`。
- 源码位置：`C:\Users\14671\Documents\一个亿目标\Arke`。

## 原因：背景图原本就是文件列表的子节点

`crates/app/src/explorer/view.rs` 的 `Explorer::render` 创建圆角的 `paper` 面板，
然后调用本文件的 `backdrop_layer()`。原函数使用绝对定位、`size_full()`、
`ObjectFit::Cover`，图片只能覆盖这块列表面板。每个分屏窗格也会独立调用它，
因此仅仅在侧边栏再画一次图，会出现不同区域各自缩放、裁切和接缝的问题。

外围布局在 `crates/app/src/workspace/render.rs`：根节点 `workspace` 先绘制
`theme::frame()`，其 `body` 才包含侧边栏、标题/地址栏和各页面。
这几个区域是文件列表图片的外层或兄弟节点，原本就不在图片覆盖范围内。
主题层 `crates/ui/src/theme.rs` 的 `paper()` 在纯色模式还是不透明的，
仅把图片移到根节点也会被原来的内容面板盖住。

设置链路是：

`Settings.background_image/background_opacity`
→ `workspace/look.rs::apply_theme`
→ `theme::set_backdrop`
→ `explorer/view.rs::backdrop_layer`。

## 已实现的修改

1. 在 `workspace/look.rs` 新增主窗口背景层，在 `workspace/render.rs` 的内容之前绘制。
   图片以整个窗口为坐标系，只进行一次 Cover 缩放裁切，窗口缩放时自动跟随。
2. 图片下面使用 `frame_solid()` 提供稳定底色，图片透明度沿用原来的滑块。
   主窗口有图片时，其显示不再取决于桌面 Mica/Acrylic 的具体颜色。
3. 新增 `theme::workspace_paper()`。全窗口背景生效时，主界面内容面板使用 15% 不透明度
   的主题底色，让图案透出并保留面板层次。该值不是用户图片滑块的数值。
4. 文件列表、分屏共享预览、首页、设置页、回收站页和更新记录页改用这个底色。
   侧边栏及标题栏原本没有另一层大面积底色，直接显示根背景。
5. 外观设置的“背景图片”卡片中新增“背景图铺满整个窗口”开关。
   新设置 `background_full_window` 默认 `true`；旧配置读取时也使用这个默认值。
   关闭开关恢复原来的列表背景绘制，避免同一张图片在两层同时绘制。
6. 图片不透明度使用 `min(100)` 而非原来的 `clamp(5, 100)`，让界面中的 0% 确实隐藏图片。
7. 新增的设置文案覆盖当前全部七种界面语言。

菜单、对话框、属性等独立窗口仍使用各自的可读底色。背景层没有增加鼠标事件处理或
`occlude()`，以免拦截文件点击、窗口拖动和拖放。

这里的“全窗口”指 Arke 绘制的客户区，包括它自绘的标题栏。
`app_windows.rs` 明确说明系统仍保留原生边框和 Snap 布局。
Windows 在客户区之外绘制的细边框和外部阴影不能由这张客户区图片直接覆盖。

## 验证状态

已经完成：

- 修改的 Rust 源码通过 Tree-sitter Rust 语法解析。
- 新增/修改的翻译项通过 YAML 解析，覆盖全部七种语言。
- 新增的 Actions 流程通过 YAML 解析及手动触发、x64 目标和只读权限检查。
- `git diff --check` 通过。

已编写但尚未运行的回归测试在 `crates/app/src/tests/background.rs`：

- 旧设置文件默认启用全窗口背景，关闭后的值可以保存并重新读取。
- 背景边界覆盖整个视口，改变窗口大小后继续覆盖。
- 分屏时维持窗口背景，且不再重复画列表背景。
- 运行中关闭开关恢复列表背景，清除图片后两种背景层都移除。

本机目前没有可用的 `cargo`、`rustc` 与 MSVC 构建环境，因此尚未执行 Rust 类型检查、
Clippy、GPUI 回归测试、Windows 真机渲染检查，也尚未生成修改版 EXE。
语法解析通过不能替代编译和实际显示验证。

## 如何生成适合这台电脑的程序

本机是 x64/AMD64，构建目标为 `x86_64-pc-windows-msvc`。

### GitHub Actions 构建

已添加 `.github/workflows/custom-background.yml`，流程名为 `custom background (x64)`。
它只在手动触发时运行，先执行格式检查、Clippy、背景回归测试，再构建 x64 EXE，
最后把 EXE 和 SHA-256 上传为 `arke-full-background-x64` 构建产物。
此流程不创建 Release，也不需要原作者的签名密钥。

需要先把本地修改提交到你自己的 Fork，并将这个工作流文件合入 Fork 的默认分支，
随后在该 Fork 的 Actions 页面启用工作流，选择 `custom background (x64)` → Run workflow。
仓库尚未推送，当前也未替你创建 Fork 或触发远程构建。
GitHub 的托管运行器是否可用及额度，以你的账户设置为准。

上游原有的 nightly 流程即使选择 dry run 也会检查原作者的签名密钥，
因此这里使用单独的构建流程，不依赖那个发布步骤。

### 本地构建

已有 Rust 与 Visual Studio C++/Windows SDK 后，在仓库目录运行：

```powershell
cargo fmt --all --check
cargo clippy --locked --workspace --all-targets -- -D warnings
cargo test --locked -p arke-app background:: -- --test-threads=1
cargo build --locked -p arke-app --bin arke --profile release-fast --target x86_64-pc-windows-msvc
```

仓库的 `rust-toolchain.toml` 固定为 Rust `1.100.0`；首次调用 Cargo 会使用 Rustup
获取该工具链。可执行文件位于 `target\x86_64-pc-windows-msvc\release-fast\arke.exe`。
此开发构建未设置官方发布源，应用内官方更新检查默认关闭，避免把修改版替换回原版。

## 编译后如何试用

1. 建议把 EXE 放到 `D:\farraginous\Arke_Custom\`，先与现用版本分开保存。
2. 运行前备份 `%APPDATA%\Arke\settings.json`，然后完全退出当前 Arke（包括托盘常驻实例）。
   否则新 EXE 可能只把请求转交给仍在运行的旧实例。
3. 运行修改版，打开“设置 → 外观 → 背景图片”，选择图片，保持“背景图铺满整个窗口”开启。
4. 先从 20%～35% 图片不透明度开始，再按照片亮度调整；滑块越高图片越明显，
   但过于复杂的高对比图案会降低文字可读性。
5. 检查标题栏、地址栏外围、展开的侧边栏、文件区、状态行、预览区是否显示同一张连续底图。
6. 改变窗口大小、最大化/还原、打开分屏、切换浅色/深色和三种材质，再切换首页和设置页。
   核对鼠标选择、双击、窗口拖动、文件拖放及窗口控制按钮。
7. 关闭开关应恢复列表背景；清除图片应恢复正常主题。

当前安装的 Arke 程序和用户配置未被本次源码修改替换。

## 后续维护

主要改动集中在应用背景布局、主题令牌和外观设置，文件系统、索引和文件操作逻辑没有修改。
保持这个分支独立，升级上游时重点复核 `workspace/render.rs`、`workspace/look.rs`、
`explorer/view.rs`、`settings.rs` 和外观卡片。
当前上游 `CONTRIBUTING.md` 明确写着暂不接受外部 Pull Request；不能假定它会合并这项修改。
