<div align="center">

# Nostalgia
### Inspired by Modo

*The modeling philosophy we loved. A new home in Blender.*

![Status: Early Development](https://img.shields.io/badge/status-early%20development-blue)
![License: GPL-3.0-or-later](https://img.shields.io/badge/license-GPL--3.0--or--later-brightgreen)
![Platform: Blender](https://img.shields.io/badge/platform-Blender-E87D0D)

[About](#about) · [Vision](#the-vision) · [Roadmap](#roadmap) · [AI-assisted development](#ai-assisted-development) · [Contributing](#contributing) · [License](#license)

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

> **Project status:** Early development. The items below describe the intended direction, not features that are already available.

| Area | Planned functionality |
| --- | --- |
| **Workflow switching** | A straightforward way to enable or disable the Nostalgia experience. |
| **Workspaces** | Dedicated modeling layouts with familiar organization and original visual design. |
| **Navigation & input** | Configurable shortcuts and viewport navigation inspired by Modo. |
| **Selection** | Convenient switching between object, vertex, edge, and polygon editing, with intuitive selection behavior. |
| **Modeling tools** | Context-aware access to Blender's mesh operations and additional tools where needed. |
| **Action centers** | Unified control over transformation origins and orientations. |
| **Falloffs** | Flexible, reusable controls for how modeling operations influence geometry. |
| **Work planes** | Temporary, geometry-aligned coordinate systems for precise modeling. |
| **Tool composition** | Explore reusable combinations of tools, action centers, and falloffs. |
| **Compatibility** | Work with Blender's native workflows and explore optional integration with existing community add-ons. |

The initial priority is a reliable, reversible workflow foundation. More advanced modeling tools will be introduced incrementally as the project matures.

## Project principles

- **Community first.** Nostalgia is intended to remain free and open source.
- **Familiarity, not imitation.** Preserve useful interactions and modeling concepts through an independently designed implementation.
- **Non-intrusive by design.** Respect the user's existing Blender configuration and working environment.
- **Native whenever possible.** Build on Blender's own tools and supported APIs before introducing custom implementations.
- **No unnecessary dependencies.** Aim for an offline-capable add-on with no telemetry or mandatory online services.
- **Transparent development.** Keep the code, design decisions, and attribution of third-party resources open to the community.

## AI-assisted development

In the interest of transparency, Nostalgia is being developed with the assistance of artificial intelligence, including ChatGPT. AI is used as a collaborative tool for research, architectural discussions, implementation, debugging, testing, and documentation.

I believe it is important to openly acknowledge its role rather than present AI-assisted work as entirely human-written. The project's vision and design decisions remain human-led, and AI-generated contributions should be reviewed, tested, and checked for licensing compatibility before being integrated. Responsibility for the project's quality, originality, and maintenance remains with its human maintainers.

AI assistance is part of the development process, not a requirement for using the add-on.

## Getting started

Nostalgia is at an early stage. No stable release or supported installation procedure is available yet.

Installation instructions, supported Blender versions, and compatibility information will be documented alongside the first usable release.

## Contributing

If you used Modo and find yourself missing aspects of its workflow, your perspective is especially welcome.

You don't need to be a developer to contribute. Feedback from artists is just as valuable as code:

- Share the Modo workflows and interactions you miss most.
- Suggest practical improvements and discuss design decisions.
- Report reproducible bugs as development progresses.
- Contribute code, tests, documentation, or original visual resources.

Please keep contributions respectful, constructive, and consistent with the project's independent implementation and open-source licensing goals.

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

Nostalgia is intended to use independently developed code and original or appropriately licensed assets. No proprietary Modo code, icons, or other resources are to be included.

---

<div align="center">

**For everyone who still misses Modo.**

</div>