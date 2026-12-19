# Forest Mail

A small 3D browser game: you drive a mail truck through a forest, collect 6 lost parcels and bring them to the ranger at the campfire. A forest beast hunts you on the way.

**Created by Abdulloh** ([@vosiqovabdulloh08-dev](https://github.com/vosiqovabdulloh08-dev))

![Menu](docs/menu.jpg)

## Play

**[Play in the browser](https://vosiqovabdulloh08-dev.github.io/forest-mail/)**, no download needed.

Or keep a copy on your computer:

1. Open [Releases](../../releases/latest) and download `ForestMail.html`.
2. Open the file in a desktop browser such as Chrome.

The whole game is one file. It needs no installation and no internet. The text in the game is in Russian, where it is called «Лесная почта».

## Controls

| Key | Action |
|---|---|
| WASD or arrows | Drive |
| Space | Horn: scares the beast away when it is close |
| G | Model gallery: look at every model up close |
| Esc | Leave the gallery |
| R | Start again |
| M | Sound on or off |

There are no touch controls, so you need a keyboard.

## What is inside

- 6 parcels to find, with a marker that shows the distance to the nearest one.
- 3 lives. The beast wanders, notices you, chases you and runs away from the horn.
- A best time that is saved in the browser.
- A forest with wind in the trees, a campfire with smoke and sparks, and dust behind the wheels.
- Trees that fade out smoothly when they come close to the camera, so they never hide the truck.
- Automatic quality: the picture gets simpler if the computer is slow.

| Driving | Mail truck |
|---|---|
| ![](docs/drive.jpg) | ![](docs/truck.jpg) |
| **Forest beast** | **Ranger camp** |
| ![](docs/beast.jpg) | ![](docs/camp.jpg) |

## How it was made

| | |
|---|---|
| Time | About 35 minutes, 19 December 2026 |
| Main language | **JavaScript**, about 700 lines |
| Also | **Python** for the 3D models (about 900 lines), **GLSL** for the sky, wind, fire and dust, **HTML/CSS** for the menu |
| 3D library | [three.js](https://threejs.org/) 0.187 |
| 3D models | Blender 5.3. All 10 models are built by one Python script |
| Sounds | Made in code with the Web Audio API: engine, horn, pickup, growl |
| Music | Free CC0 track by Komiku, see [CREDITS.md](CREDITS.md) |
| Build tool | esbuild: packs the code, models and music into one HTML file |

The work went in this order:

1. A Python script builds the truck, beast, ranger, camp, trees and other models in Blender and saves them as GLB files.
2. The JavaScript code makes the hills and the road, plants the forest and runs the rules: driving, parcels, lives and the beast.
3. Wind, fire, smoke, dust, sounds and music bring the forest to life.
4. A test bot played the game with the real keys, both to a win and to a loss, and the screenshots were checked for mistakes.

### Where to look in the code

| File | What it does |
|---|---|
| `src/main.js` | The game itself: world, truck, beast, rules, camera |
| `src/fx.js` | Campfire and dust |
| `src/sound.js` | Sounds and music |
| `src/index.html` | Menu and on-screen text |
| `blender/make.py` | Builds all the 3D models |
| `models/*.glb` | The finished models |

### Build it yourself

You need [Node.js](https://nodejs.org/). This creates `ForestMail.html`:

```
npm install
npm run build
```

To rebuild the models, you also need Blender 5.3:

```
blender -b --factory-startup --python blender/make.py
```
