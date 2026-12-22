<div align="center">

# Nostalgia
### Inspired by Modo

*The modeling philosophy we loved. A new home in Blender.*

![Status: Early Development](https://img.shields.io/badge/status-early%20development-blue)
![License: GPL-3.0-or-later](https://img.shields.io/badge/license-GPL--3.0--or--later-brightgreen)
![Platform: Blender](https://img.shields.io/badge/platform-Blender-E87D0D)

[About](#about) · [Vision](#the-vision) · [Roadmap](#roadmap) · [Independent development](#independent-clean-room-development) · [AI-assisted development](#ai-assisted-development) · [Getting started](#getting-started) · [Contributing](#contributing) · [License](#license)

</div>

---

## About

I've been a Modo user since version 203, and it has always held a special place in my creative journey.

Over the years, I came to appreciate not only its modeling tools, but also the philosophy behind them: the freedom to combine tools, the way the interface supported the creative process, and the natural flow between an idea and its realization.

When Foundry announced that Modo's development would come to an end, I moved on to other software. While I discovered many excellent tools along the way, I kept missing something about Modo — not necessarily a particular feature or button, but the way it felt to work with it.

That feeling is what inspired **Nostalgia**.

I decided to explore what Blender could offer as a foundation for bringing as much of Modo's modeling philosophy as possible into a modern, actively developed, open-source environment.

Nostalgia is my way of paying tribute to a piece of software that has meant a great deal to me, and hopefully giving something useful back to the community that loved it just as much.

## The vision

**Nostalgia is a free and open-source Blender add-on project inspired by Modo's modeling workflow.**

The goal is not to recreate Modo itself or replace Blender, but to build a cohesive, familiar modeling experience that embraces Blender's strengths while preserving the ideas that made Modo such a pleasure to use.

Nostalgia aims to bring together familiar interactions, thoughtfully organized modeling tools, and flexible ways to combine them within an original, integrated working environment.

### Respect Blender. Preserve the workflow.

A fundamental design goal is that Nostalgia should be entirely optional and reversible:

- The standard Blender workspace and keymap should remain intact.
- Nostalgia-specific workspaces, menus, tools, and keyboard shortcuts should be activated only when requested.
- Switching back to Blender should restore its normal working experience without losing the user's modeling work.
- The add-on should rely on Blender's supported APIs and avoid modifying Blender's installation or overwriting user preferences.
- Projects should remain usable in standard Blender wherever possible.

Nostalgia should feel like an alternative way of working *within* Blender, not a separate application built on top of it.

## Roadmap

> **Project status:** Early development. **v0.4.0** is the current release: the foundation is in place and usable, and everything is still being refined with feedback from real use.

| Area | Status | What is there / what is planned |
| --- | --- | --- |
| **Workflow switching** | ✅ Available | One switch turns the Nostalgia experience on and off. Switching off restores Blender exactly as it was: theme, workspace, 3D cursor, pivot, orientation, overlays and tools. |
| **Workspaces** | 🔧 Refining | *Model* and *UV* layouts with a left toolbox and a right column (items, shading, groups, images / properties, display). Proportions and details are being tuned. |
| **Look & feel** | ✅ Available | Dark theme with an orange accent and original icons, applied only while Nostalgia is on. |
| **Navigation & input** | ✅ Available | Alt + mouse navigation, Modo-style shortcuts and a views pie. Shortcuts are being checked against real Modo habits. |
| **Selection** | ✅ Available | Vertices / edges / polygons / items on 1–2–3–5, Space to cycle, loop, ring, grow, shrink, connected. |
| **Tool handles** | ✅ Available | Move, Rotate, Scale and Transform on W / E / R / T with their own handles and *advanced handles* that show distances, angles and scale while dragging. |
| **Modeling tools** | 🔧 Growing | A toolbox of about 70 commands (Basic, Mesh Edit, Vertex, Edge, Polygon, Deform) and a live **Polygon Bevel** with Inset and Shift handles. Edge and vertex bevels in the same style are planned. |
| **Action centers** | ✅ Available | Automatic, Selection, Element, Local, Origin and Workplane presets. |
| **Falloffs** | ✅ Available | Linear, Radial, Selection and Element falloffs that also drive the tool handles. On-screen handles to shape the falloffs are planned. |
| **Work planes** | ✅ Available | Automatic workplane that follows the view, or aligned to selection, view or cursor, with its own grid and menu. |
| **Item list** | ✅ Available | A clean hierarchy with groups, filters, visibility / render / lock columns and Modo-style selection. |
| **Shader tree** | 📋 Planned | A layer-based material stack that builds Blender's node tree for you. |
| **Menus** | 📋 Planned | Menu bar and context menus organized the way Modo users expect. |
| **Tool composition** | 📋 Planned | Reusable combinations of tools, action centers and falloffs. |
| **Precision** | 📋 Planned | Snapping and typed values while dragging Nostalgia's handles. |
| **Compatibility** | 🔄 Ongoing | Work alongside Blender's native workflows and explore optional integration with community add-ons. |

The priority remains a reliable, reversible foundation. New tools are added incrementally and documented in the [changelog](CHANGELOG.md).

## Independent, clean-room development

Nostalgia is built entirely from scratch. It reproduces the *ideas* and the *way of working* that Modo users know, never Modo's implementation.

- **No reverse engineering.** Modo's software, plug-ins, file formats and data have not been decompiled, disassembled, inspected or analysed in any way.
- **No Modo code or scripts.** No source code, SDK samples, scripts, kits, configuration files or other code from Modo or Foundry has been used, copied, translated or adapted.
- **No Modo assets.** No icons, images, themes, sounds, documentation text or other resources from Modo are included. Nostalgia's icons are original artwork, drawn by a script that is part of this repository, and its colors are an independent interpretation.
- **Reproduced from experience, not from code.** Every feature was written from scratch on top of Blender's public Python API. It is based only on how Modo behaves from a user's point of view: years of personal experience with the software and publicly available descriptions of its workflow.
- **Familiar names, used descriptively.** Terms such as *workplane*, *falloff*, *action center* or *item list* describe general modeling concepts. They are used so that Modo users can find their way, and do not imply any connection with Foundry.

Contributions must follow the same rules: please do not submit anything derived from Modo's code, scripts or assets, or from reverse engineering of any kind.

If you are a rights holder and believe something in this project should not be here, please [open an issue](https://github.com/MaxFerretti/nostalgia-inspired-by-Modo/issues): it will be reviewed and addressed promptly.

## Project principles

- **Community first.** Nostalgia is intended to remain free and open source.
- **Familiarity, not imitation.** Preserve useful interactions and modeling concepts through an independently designed implementation.
- **Non-intrusive by design.** Respect the user's existing Blender configuration and working environment.
- **Native whenever possible.** Build on Blender's own tools and supported APIs before introducing custom implementations.
- **No unnecessary dependencies.** Aim for an offline-capable add-on with no telemetry or mandatory online services.
- **Transparent development.** Keep the code, design decisions, and attribution of third-party resources open to the community.

## AI-assisted development

In the interest of transparency, Nostalgia is being developed with the assistance of artificial intelligence, including ChatGPT (OpenAI) and Claude (Anthropic). AI is used as a collaborative tool for research, architectural discussions, implementation, debugging, testing, and documentation.

I believe it is important to openly acknowledge its role rather than present AI-assisted work as entirely human-written. The project's vision and design decisions remain human-led, and AI-generated contributions should be reviewed, tested, and checked for licensing compatibility before being integrated. Responsibility for the project's quality, originality, and maintenance remains with its human maintainers.

AI assistance is part of the development process, not a requirement for using the add-on.

## Getting started

Nostalgia requires **Blender 5.0 or later**.

1. Download `nostalgia-<version>.zip` from the [latest release](https://github.com/MaxFerretti/nostalgia-inspired-by-Modo/releases/latest).
2. In Blender, open **Edit → Preferences → Get Extensions**, then **▾ → Install from Disk…** and choose the zip.
3. Turn on **Nostalgia** with the button in the 3D Viewport header. Turn it off at any time to get your usual Blender back.

Nostalgia is still in early development: expect changes between releases, and please report anything that does not behave as you would expect.

## Contributing

If you used Modo and find yourself missing aspects of its workflow, your perspective is especially welcome.

You don't need to be a developer to contribute. Feedback from artists is just as valuable as code:

- Share the Modo workflows and interactions you miss most.
- Suggest practical improvements and discuss design decisions.
- Report reproducible bugs as development progresses.
- Contribute code, tests, documentation, or original visual resources.

Please keep contributions respectful, constructive, and consistent with the project's [independent, clean-room implementation](#independent-clean-room-development) and open-source licensing goals.

## Acknowledgments

Nostalgia is a tribute to the people who created and developed Modo, from its original Luxology team through its years at Foundry, and to the artists who built a creative community around it.

It also owes its existence to Blender and the extraordinary community that continues to make professional 3D tools accessible to everyone.

The [Maya Workflow Kit for Blender](https://github.com/5hyuns/maya-workflow-kit-for-blender) provided inspiration for the idea of an optional, reversible workflow extension.

Thank you to everyone who has helped shape these tools and communities.

## License

Nostalgia is intended to be distributed under the **GNU General Public License, version 3 or later (GPL-3.0-or-later)**.

Third-party code and resources, if incorporated, will be credited and distributed in accordance with their respective compatible licenses.

### Independence and trademarks

Nostalgia is an independent community project. It is not affiliated with, endorsed by, or sponsored by Foundry or the Blender Foundation.

Modo and Blender are trademarks of their respective owners. References to Modo are intended solely to acknowledge the project's inspiration and describe the modeling workflow it aims to support.

Nostalgia contains only independently developed code and original or appropriately licensed assets. No proprietary Modo code, icons or other resources are included: see [Independent, clean-room development](#independent-clean-room-development).

---

<div align="center">

**For everyone who still misses Modo.**

</div>