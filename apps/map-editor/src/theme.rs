//! The editor's look, every colour the author can change (View > Theme…):
//! accent, panels, windows, inputs, buttons, text, borders, the Scene's
//! background, corner roundness and text size. Saved in the prefs.

use eframe::egui::{self, Color32};
use serde::{Deserialize, Serialize};

type Rgb = [u8; 3];

#[derive(Serialize, Deserialize, Clone, Copy, Debug, PartialEq)]
#[serde(default)]
pub struct Theme {
    /// Start from egui's light widgets (shadows, contrast) instead of dark.
    pub light: bool,
    /// Selection, active tool, links, focus.
    pub accent: Rgb,
    /// Side and bottom panels.
    pub panel: Rgb,
    /// Floating windows and menus.
    pub window: Rgb,
    /// Text boxes, sliders, the darkest wells.
    pub input: Rgb,
    /// Buttons at rest.
    pub button: Rgb,
    /// Buttons under the mouse.
    pub hover: Rgb,
    pub text: Rgb,
    /// Hints and counts.
    pub weak_text: Rgb,
    /// Separators and outlines.
    pub border: Rgb,
    /// The Scene behind the map; `None` uses the chapter's own sky.
    pub scene: Option<Rgb>,
    /// Corner radius of buttons and panels, px.
    pub rounding: f32,
    /// Text size multiplier.
    pub text_scale: f32,
}

impl Default for Theme {
    fn default() -> Self {
        PRESETS[0].1
    }
}

/// Starting points in the Theme window; the first is the default (dark, orange).
pub const PRESETS: [(&str, Theme); 5] = [
    (
        "Raven",
        Theme {
            light: false,
            accent: [232, 156, 56],
            panel: [22, 24, 29],
            window: [30, 33, 40],
            input: [13, 14, 18],
            button: [44, 48, 57],
            hover: [58, 63, 75],
            text: [220, 224, 232],
            weak_text: [128, 135, 150],
            border: [43, 47, 56],
            scene: None,
            rounding: 5.0,
            text_scale: 1.0,
        },
    ),
    (
        "Dark",
        Theme {
            light: false,
            accent: [196, 120, 40],
            panel: [27, 27, 27],
            window: [32, 32, 32],
            input: [10, 10, 10],
            button: [60, 60, 60],
            hover: [70, 70, 70],
            text: [210, 210, 210],
            weak_text: [130, 130, 130],
            border: [60, 60, 60],
            scene: None,
            rounding: 3.0,
            text_scale: 1.0,
        },
    ),
    (
        "Light",
        Theme {
            light: true,
            accent: [214, 120, 30],
            panel: [242, 242, 242],
            window: [248, 248, 248],
            input: [255, 255, 255],
            button: [225, 225, 225],
            hover: [210, 210, 210],
            text: [30, 30, 30],
            weak_text: [110, 110, 110],
            border: [190, 190, 190],
            scene: None,
            rounding: 3.0,
            text_scale: 1.0,
        },
    ),
    (
        "Midnight",
        Theme {
            light: false,
            accent: [90, 140, 240],
            panel: [20, 23, 32],
            window: [26, 30, 42],
            input: [10, 12, 18],
            button: [42, 48, 66],
            hover: [56, 64, 88],
            text: [214, 222, 240],
            weak_text: [125, 135, 160],
            border: [50, 58, 80],
            scene: Some([14, 18, 28]),
            rounding: 5.0,
            text_scale: 1.0,
        },
    ),
    (
        "Forest",
        Theme {
            light: false,
            accent: [110, 180, 90],
            panel: [24, 30, 24],
            window: [30, 37, 30],
            input: [12, 16, 12],
            button: [46, 58, 46],
            hover: [60, 76, 60],
            text: [218, 228, 210],
            weak_text: [130, 150, 125],
            border: [56, 70, 56],
            scene: None,
            rounding: 4.0,
            text_scale: 1.0,
        },
    ),
];

fn c(rgb: Rgb) -> Color32 {
    Color32::from_rgb(rgb[0], rgb[1], rgb[2])
}

/// A colour moved `t` of the way toward `to`.
fn mix(a: Rgb, to: Rgb, t: f32) -> Color32 {
    let m = |i: usize| (a[i] as f32 + (to[i] as f32 - a[i] as f32) * t).round() as u8;
    Color32::from_rgb(m(0), m(1), m(2))
}

impl Theme {
    /// Apply to every egui widget, panel and window.
    pub fn apply(&self, ctx: &egui::Context) {
        let mut v = if self.light { egui::Visuals::light() } else { egui::Visuals::dark() };
        let ac = c(self.accent);
        v.panel_fill = c(self.panel);
        v.window_fill = c(self.window);
        v.extreme_bg_color = c(self.input);
        v.text_edit_bg_color = Some(c(self.input));
        v.faint_bg_color = mix(self.panel, self.button, 0.35);
        v.code_bg_color = c(self.input);
        v.hyperlink_color = ac;
        v.selection.bg_fill = ac;
        v.selection.stroke.color = if self.light { Color32::BLACK } else { Color32::WHITE };
        v.window_stroke.color = c(self.border);
        v.weak_text_color = Some(c(self.weak_text));
        let r = egui::CornerRadius::same(self.rounding.round().clamp(0.0, 16.0) as u8);
        v.window_corner_radius = egui::CornerRadius::same((self.rounding * 2.0).round().clamp(0.0, 24.0) as u8);
        v.menu_corner_radius = r;
        let w = &mut v.widgets;
        w.noninteractive.bg_fill = c(self.panel);
        w.noninteractive.weak_bg_fill = c(self.panel);
        w.noninteractive.bg_stroke.color = c(self.border);
        w.noninteractive.fg_stroke.color = c(self.text);
        w.inactive.bg_fill = c(self.button);
        w.inactive.weak_bg_fill = c(self.button);
        w.inactive.fg_stroke.color = c(self.text);
        w.hovered.bg_fill = c(self.hover);
        w.hovered.weak_bg_fill = c(self.hover);
        w.hovered.bg_stroke.color = ac;
        w.hovered.fg_stroke.color = c(self.text);
        w.active.bg_fill = mix(self.accent, self.button, 0.25);
        w.active.weak_bg_fill = mix(self.accent, self.button, 0.25);
        w.active.fg_stroke.color = c(self.text);
        w.open.bg_fill = c(self.hover);
        w.open.weak_bg_fill = c(self.hover);
        w.open.fg_stroke.color = c(self.text);
        for s in [&mut w.noninteractive, &mut w.inactive, &mut w.hovered, &mut w.active, &mut w.open] {
            s.corner_radius = r;
        }
        // Hairline outlines, a soft shadow and a clear focus ring read as
        // "designed"; egui's defaults are flat 1px greys.
        v.window_shadow = egui::Shadow { offset: [0, 6], blur: 18, spread: 0, color: Color32::from_black_alpha(if self.light { 40 } else { 110 }) };
        v.popup_shadow = v.window_shadow;
        v.selection.stroke = egui::Stroke::new(1.0, mix(self.accent, if self.light { [0, 0, 0] } else { [255, 255, 255] }, 0.35));
        v.widgets.noninteractive.bg_stroke = egui::Stroke::new(1.0, c(self.border));
        v.widgets.inactive.bg_stroke = egui::Stroke::new(1.0, mix(self.border, self.button, 0.5));
        v.widgets.hovered.bg_stroke = egui::Stroke::new(1.0, mix(self.accent, self.button, 0.45));
        v.widgets.active.bg_stroke = egui::Stroke::new(1.0, ac);
        v.widgets.hovered.expansion = 0.0;
        v.widgets.active.expansion = 0.0;
        v.slider_trailing_fill = true;
        v.striped = false;
        ctx.set_visuals(v);
        let scale = self.text_scale.clamp(0.7, 1.6);
        ctx.global_style_mut(|s| {
            s.spacing.item_spacing = egui::vec2(8.0, 6.0);
            s.spacing.button_padding = egui::vec2(10.0, 4.0);
            s.spacing.interact_size.y = 24.0;
            s.spacing.menu_margin = egui::Margin::same(8);
            s.spacing.window_margin = egui::Margin::same(12);
            s.spacing.scroll = egui::style::ScrollStyle::floating();
            s.spacing.scroll.floating_width = 5.0;
            s.spacing.scroll.bar_width = 8.0;
            // From egui's own sizes each time, so the scale never compounds.
            s.text_styles = egui::Style::default().text_styles;
            for f in s.text_styles.values_mut() {
                f.size *= scale;
            }
        });
    }

    /// The Scene background, linear 0..1, when the theme sets one.
    pub fn scene_linear(&self) -> Option<[f32; 4]> {
        self.scene.map(|s| {
            let l = |v: u8| (v as f32 / 255.0).powf(2.2);
            [l(s[0]), l(s[1]), l(s[2]), 1.0]
        })
    }

    /// The Theme window's body. True when something changed.
    pub fn ui(&mut self, ui: &mut egui::Ui) -> bool {
        let before = *self;
        ui.horizontal_wrapped(|ui| {
            ui.label("Start from");
            for (name, t) in PRESETS {
                if ui.button(name).clicked() {
                    *self = t;
                }
            }
        });
        ui.separator();
        egui::Grid::new("theme_colours").num_columns(2).spacing([12.0, 6.0]).show(ui, |ui| {
            let row = |ui: &mut egui::Ui, label: &str, tip: &str, rgb: &mut Rgb| {
                ui.label(label).on_hover_text(tip);
                ui.color_edit_button_srgb(rgb);
                ui.end_row();
            };
            row(ui, "Accent", "Selection, the active tool, links, focus", &mut self.accent);
            row(ui, "Panels", "Hierarchy, Inspector, Project, the menu bar", &mut self.panel);
            row(ui, "Windows", "Floating windows and menus", &mut self.window);
            row(ui, "Inputs", "Text boxes and sliders", &mut self.input);
            row(ui, "Buttons", "Buttons at rest", &mut self.button);
            row(ui, "Hover", "Buttons under the mouse", &mut self.hover);
            row(ui, "Text", "Labels and buttons", &mut self.text);
            row(ui, "Dim text", "Hints and counts", &mut self.weak_text);
            row(ui, "Borders", "Separators and outlines", &mut self.border);
            ui.label("Scene background").on_hover_text("Behind the map; off = the chapter's own sky");
            ui.horizontal(|ui| {
                let mut own = self.scene.is_some();
                if ui.checkbox(&mut own, "").changed() {
                    self.scene = own.then_some(self.scene.unwrap_or([30, 34, 40]));
                }
                match &mut self.scene {
                    Some(s) => {
                        ui.color_edit_button_srgb(s);
                    }
                    None => {
                        ui.label(egui::RichText::new("the chapter's sky").weak());
                    }
                }
            });
            ui.end_row();
            ui.label("Light widgets").on_hover_text("Shadows and contrast tuned for light colours");
            ui.checkbox(&mut self.light, "");
            ui.end_row();
            ui.label("Roundness");
            ui.add(egui::Slider::new(&mut self.rounding, 0.0..=12.0).suffix(" px"));
            ui.end_row();
            ui.label("Text size");
            ui.add(egui::Slider::new(&mut self.text_scale, 0.8..=1.4).fixed_decimals(2).suffix("×"));
            ui.end_row();
        });
        ui.separator();
        let import_open = ui.scope_id().with("theme_import_open");
        ui.horizontal(|ui| {
            if crate::icons::text_button(ui, crate::icons::Icon::Undo, "Reset to default").clicked() {
                *self = Theme::default();
            }
            if crate::icons::text_button(ui, crate::icons::Icon::Copy, "Copy as text").on_hover_text("Share it: paste it into Import on another machine").clicked() {
                ui.ctx().copy_text(serde_json::to_string(self).unwrap_or_default());
            }
            if crate::icons::text_button(ui, crate::icons::Icon::Import, "Import…").on_hover_text("Paste a copied theme").clicked() {
                ui.memory_mut(|m| m.data.insert_temp(import_open, true));
            }
        });
        if ui.memory(|m| m.data.get_temp::<bool>(import_open).unwrap_or(false)) {
            let id = ui.scope_id().with("theme_import_text");
            let mut text: String = ui.memory(|m| m.data.get_temp(id).unwrap_or_default());
            ui.add(egui::TextEdit::multiline(&mut text).desired_rows(2).hint_text("Paste a theme here").desired_width(f32::INFINITY));
            if let Ok(t) = serde_json::from_str::<Theme>(text.trim()) {
                *self = t;
                text.clear();
                ui.memory_mut(|m| m.data.insert_temp(import_open, false));
            }
            ui.memory_mut(|m| m.data.insert_temp(id, text));
        }
        *self != before
    }
}

/// Frame for the slim bars under the menu: panel colour, a hairline below.
pub fn bar_frame(ui: &egui::Ui) -> egui::Frame {
    egui::Frame::new()
        .fill(ui.visuals().panel_fill)
        .inner_margin(egui::Margin::symmetric(10, 4))
        .stroke(egui::Stroke::new(1.0, ui.visuals().widgets.noninteractive.bg_stroke.color))
}

/// A thin vertical rule between groups of tools.
pub fn group_gap(ui: &mut egui::Ui) {
    ui.add_space(6.0);
    let (r, _) = ui.allocate_exact_size(egui::vec2(1.0, 16.0), egui::Sense::hover());
    ui.painter().rect_filled(r, 0.0, ui.visuals().widgets.noninteractive.bg_stroke.color);
    ui.add_space(6.0);
}

/// Tabs with an accent underline on the open one, replacing the stock
/// selectable buttons. Returns true when the choice changed.
pub fn tabs<T: PartialEq + Clone>(ui: &mut egui::Ui, cur: &mut T, items: &[(T, String)]) -> bool {
    let mut changed = false;
    let accent = ui.visuals().selection.bg_fill;
    for (v, label) in items {
        let on = cur == v;
        let col = if on { ui.visuals().strong_text_color() } else { ui.visuals().weak_text_color() };
        let galley = ui.painter().layout_no_wrap(label.clone(), egui::TextStyle::Button.resolve(ui.style()), col);
        let (r, resp) = ui.allocate_exact_size(egui::vec2(galley.size().x, 22.0), egui::Sense::click());
        let col = if !on && resp.hovered() { ui.visuals().text_color() } else { col };
        ui.painter().galley(egui::pos2(r.left(), r.center().y - galley.size().y / 2.0), galley, col);
        if on {
            ui.painter().rect_filled(egui::Rect::from_min_max(egui::pos2(r.left(), r.bottom() - 2.0), r.right_bottom()), 1.0, accent);
        }
        if resp.clicked() && !on {
            *cur = v.clone();
            changed = true;
        }
    }
    changed
}

/// Small-caps style panel title.
pub fn title(ui: &mut egui::Ui, text: &str) {
    ui.label(egui::RichText::new(text.to_uppercase()).small().strong().extra_letter_spacing(0.8).color(ui.visuals().weak_text_color()));
}

/// A rounded card for a group of related fields in a side panel.
pub fn card<R>(ui: &mut egui::Ui, add: impl FnOnce(&mut egui::Ui) -> R) -> R {
    let v = ui.visuals();
    egui::Frame::new()
        .fill(v.faint_bg_color)
        .stroke(egui::Stroke::new(1.0, v.widgets.noninteractive.bg_stroke.color))
        .corner_radius(8.0)
        .inner_margin(egui::Margin::same(10))
        .show(ui, |ui| {
            ui.set_width(ui.available_width());
            add(ui)
        })
        .inner
}

/// A card with a small-caps title above it (what CollapsingHeader was).
pub fn section<R>(ui: &mut egui::Ui, name: &str, add: impl FnOnce(&mut egui::Ui) -> R) -> R {
    ui.add_space(6.0);
    title(ui, name);
    ui.add_space(2.0);
    card(ui, add)
}

/// A button filling `w`, the accent colour when `primary`.
pub fn wide_button(ui: &mut egui::Ui, w: f32, text: &str, primary: bool) -> egui::Response {
    let mut b = egui::Button::new(egui::RichText::new(text).strong().color(if primary { egui::Color32::BLACK } else { ui.visuals().text_color() })).min_size(egui::vec2(w, 28.0));
    if primary {
        b = b.fill(ui.visuals().selection.bg_fill);
    }
    ui.add(b)
}

/// An option button: outlined at rest, accent-filled when chosen.
pub fn chip<T: PartialEq>(ui: &mut egui::Ui, cur: &mut T, v: T, label: &str) -> egui::Response {
    let on = *cur == v;
    let accent = ui.visuals().selection.bg_fill;
    let txt = egui::RichText::new(label).color(if on { egui::Color32::BLACK } else { ui.visuals().text_color() });
    let mut b = egui::Button::new(txt).min_size(egui::vec2(0.0, 26.0));
    b = if on { b.fill(accent).stroke(egui::Stroke::NONE) } else { b.fill(egui::Color32::TRANSPARENT).stroke(egui::Stroke::new(1.0, ui.visuals().widgets.inactive.bg_stroke.color)) };
    let r = ui.add(b);
    if r.clicked() && !on {
        *cur = v;
    }
    r
}

/// A big clickable choice: a headline and one plain sentence under it.
pub fn choice(ui: &mut egui::Ui, w: f32, head: &str, body: &str) -> egui::Response {
    let (r, resp) = ui.allocate_exact_size(egui::vec2(w, 92.0), egui::Sense::click());
    let v = ui.visuals();
    let accent = v.selection.bg_fill;
    let fill = if resp.hovered() { accent.gamma_multiply(0.18) } else { v.faint_bg_color };
    let line = if resp.hovered() { accent } else { v.widgets.noninteractive.bg_stroke.color };
    ui.painter().rect(r, 10.0, fill, egui::Stroke::new(1.0, line), egui::StrokeKind::Inside);
    let strong = ui.visuals().strong_text_color();
    let weak = ui.visuals().weak_text_color();
    ui.painter().text(r.left_top() + egui::vec2(14.0, 12.0), egui::Align2::LEFT_TOP, head, egui::FontId::proportional(16.0), strong);
    let g = ui.painter().layout(body.to_owned(), egui::FontId::proportional(13.0), weak, w - 28.0);
    ui.painter().galley(r.left_top() + egui::vec2(14.0, 38.0), g, weak);
    resp.on_hover_cursor(egui::CursorIcon::PointingHand)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_theme_round_trips_and_partial_ones_load() {
        let t = PRESETS[3].1;
        let back: Theme = serde_json::from_str(&serde_json::to_string(&t).unwrap()).unwrap();
        assert_eq!(back, t);
        // Fields a saved theme lacks take the default's.
        let partial: Theme = serde_json::from_str(r#"{"accent":[1,2,3]}"#).unwrap();
        assert_eq!(partial.accent, [1, 2, 3]);
        assert_eq!(partial.panel, Theme::default().panel);
    }

    #[test]
    fn applying_sets_the_colours() {
        let ctx = egui::Context::default();
        let t = Theme { panel: [1, 2, 3], accent: [200, 10, 10], ..Theme::default() };
        t.apply(&ctx);
        let v = ctx.global_style().visuals.clone();
        assert_eq!(v.panel_fill, Color32::from_rgb(1, 2, 3));
        assert_eq!(v.selection.bg_fill, Color32::from_rgb(200, 10, 10));
    }
}
