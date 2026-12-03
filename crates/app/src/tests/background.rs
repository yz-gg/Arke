//! Workspace background coverage, live scope changes and persisted preferences.

use super::*;
use crate::settings::{Settings, SettingsStore};
use gpui::{point, px, size};

/// Old settings enable the full-window scope; explicitly choosing list-only survives a save.
#[test]
fn background_scope_persists_and_defaults_to_the_whole_window() {
    let old: Settings = serde_json::from_str(
        r#"{"background_image":"C:\\pictures\\sky.png","background_opacity":40}"#,
    )
    .unwrap();
    assert!(old.background_full_window);
    assert_eq!(old.background_opacity, 40);
    let list_only = Settings {
        background_full_window: false,
        ..old
    };
    let saved = serde_json::to_string(&list_only).unwrap();
    let restored: Settings = serde_json::from_str(&saved).unwrap();
    assert!(!restored.background_full_window);
    assert_eq!(restored.background_image, list_only.background_image);
}

/// A single workspace-sized image survives resizes and split view. Switching scope live brings
/// back the per-list image; clearing it removes both layers without changing the folder.
#[gpui::test]
fn background_covers_the_window_and_switches_scope_live(cx: &mut TestAppContext) {
    let sandbox = tempfile::tempdir().unwrap();
    let path = sandbox.path().join("background.png");
    image::RgbaImage::from_pixel(2, 2, image::Rgba([80, 110, 140, 255]))
        .save(&path)
        .unwrap();
    let fs = FakeFs::new();
    fs.insert_dir(r"C:\background", vec![file("a.txt", 1)]);
    let (ws, cx) = setup_workspace(cx, fs, r"C:\background");
    let view = ws.update(cx, |ws, _| ws.active_view().clone());
    wait_until(cx, &view, "load", loaded(r"C:\background"));
    cx.update(|_, cx| {
        SettingsStore::global(cx).update(cx, |store, cx| {
            store.update(
                |st| {
                    st.background_image = Some(path);
                    st.background_full_window = true;
                },
                cx,
            );
        });
    });
    for viewport in [size(px(1280.), px(800.)), size(px(1000.), px(650.))] {
        cx.simulate_resize(viewport);
        cx.run_until_parked();
        let background = cx
            .debug_bounds("window-backdrop")
            .expect("window background");
        assert_eq!(background.origin, point(px(0.), px(0.)));
        assert_eq!(background.size, viewport);
        assert!(cx.debug_bounds("list-backdrop").is_none());
        let paper = cx.debug_bounds("paper").expect("file list");
        assert!(paper.origin.x > background.origin.x);
        assert!(paper.origin.y > background.origin.y);
    }
    view.update(cx, |_, cx| cx.emit(ExplorerEvent::ToggleSplit));
    cx.run_until_parked();
    assert_eq!(
        cx.debug_bounds("window-backdrop").unwrap().size,
        cx.update(|window, _| window.viewport_size())
    );
    assert!(cx.debug_bounds("list-backdrop").is_none());

    cx.update(|_, cx| {
        SettingsStore::global(cx).update(cx, |store, cx| {
            store.update(|st| st.background_full_window = false, cx);
        });
    });
    cx.run_until_parked();
    assert!(cx.debug_bounds("window-backdrop").is_none());
    assert!(cx.debug_bounds("list-backdrop").is_some());

    cx.update(|_, cx| {
        SettingsStore::global(cx).update(cx, |store, cx| {
            store.update(|st| st.background_image = None, cx);
        });
    });
    cx.run_until_parked();
    assert!(cx.debug_bounds("window-backdrop").is_none());
    assert!(cx.debug_bounds("list-backdrop").is_none());
    assert!(view.update(cx, |view, _| loaded(r"C:\background")(view)));
}
