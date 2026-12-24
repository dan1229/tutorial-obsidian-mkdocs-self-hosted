# Tutorial: Self-Hosted Obsidian Notes with MkDocs
#### By: [Daniel Nazarian](https://www.danielnazarian.com) 🐧👹
##### Contact me at <dnaz@danielnazarian.com>

-------------------------------------------------------

## Description

This repository contains everything you need to set up a self-hosted website for your Obsidian notes using MkDocs. It provides templates and configuration files to help you publish selected notes from your Obsidian vault to a beautiful, searchable website.

## Quick Start

1. Copy these files into your Obsidian vault: `deploy.yml` goes in `.github/workflows/`, the `.py` scripts go in `.scripts/`
2. End each note you want to publish with a `## Tags` heading, and put `#publish-me` under it
3. Configure your `mkdocs.yml` (use either basic or advanced template)
4. Run `python .scripts/publish_filter.py --list` to see exactly which notes would go public
5. Set up GitHub Pages in your repository settings
6. Push your changes - GitHub Actions will handle the rest!

**Already using an older version?** The tag used to count anywhere in a note. Now it only counts under the last `## Tags` heading. `--list` names any note it skips for this.

## File Overview

### 📄 mkdocs.yml Templates

Two configuration templates are provided:

- `mkdocs.yml.basic`: A minimal configuration to get started quickly
- `mkdocs.yml.adv`: A feature-rich configuration with:
  - Material theme customization
  - Dark/light mode support
  - Advanced markdown extensions
  - Search functionality
  - Custom navigation
  - And more!

### 🔄 GitHub Actions Workflow / CD Pipeline

The `deploy.yml` workflow handles:
- Setting up Python and dependencies
- Filtering notes with `#publish-me` tag
- Excluding private folders (Journal, TODO, etc.)
- Processing Obsidian-specific features
- Deploying to GitHub Pages

### 🔒 Publish Filter

`publish_filter.py` decides what goes public:
- Only notes with `#publish-me` under their `## Tags` heading, plus `index.md` at the top of your vault, which is your home page
- Never anything in an excluded folder (edit `NEVER_PUBLISH_FOLDERS` for your vault)
- Stops the build if a note contains something that looks sensitive: emails, booking codes, flight numbers, hotel addresses

It's a safety net, not a guarantee, so still read a note before you tag it. For a false positive, add `<!-- publish-ok -->` to that line.

### 🛠️ Formatting Scripts

- `convert_wikilinks.py`: Turns `[[wiki-links]]` into links that work across folders. Links to unpublished notes become plain text, so the note's name still shows
- `preprocess_dataviews.py`: Replaces Obsidian Dataview blocks with a plain text placeholder
- More scripts can be added for additional Obsidian feature support


## Setup Instructions

See my blog post [here](https://danielnazarian.com/blog/posts/0d7a916e-cd8f-4931-82a5-f206ab1a938e/) to get started.


## Customization

- Modify the theme in `mkdocs.yml`
- Add custom CSS/JS in the `.overrides` directory
- Adjust preprocessing scripts for your needs
- Customize the GitHub Actions workflow

## License

[MIT](LICENSE)

-------------------------------------------------------

##### Copyright © [Daniel Nazarian](https://danielnazarian.com)
