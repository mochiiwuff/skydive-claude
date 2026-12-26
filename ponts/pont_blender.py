"""Chargé par Blender au démarrage (blender --python). Exécute les scripts déposés dans ce dossier par l'app, dans la scène ouverte."""
import contextlib
import io
import json
import math
import os
import random
import time
import traceback

import bmesh
import bpy
import mathutils
from mathutils import Vector

ICI = os.path.dirname(os.path.abspath(__file__))
DEMANDE, REPONSE, VIVANT = (os.path.join(ICI, "blender." + n) for n in ("demande.json", "reponse.json", "vivant"))
dernier, signe = None, 0.0


# --- raccourcis offerts aux scripts ---
def mat(nom, couleur=(0.8, 0.8, 0.8), metal=0.0, rugueux=0.4, lumiere=0.0, verre=0.0, objet=None):
    m = bpy.data.materials.get(nom) or bpy.data.materials.new(nom)
    if m.node_tree is None:
        m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    c = (*couleur[:3], 1.0)
    for k, v in (("Base Color", c), ("Metallic", metal), ("Roughness", rugueux), ("Transmission Weight", verre), ("Emission Color", c), ("Emission Strength", lumiere)):
        if k in b.inputs:
            b.inputs[k].default_value = v
    m.diffuse_color = c
    if objet is not None:
        objet.data.materials.clear()
        objet.data.materials.append(m)
    return m


def lisse(objet, niveaux=2, biseau=0.0):
    if biseau:
        b = objet.modifiers.new("Biseau", "BEVEL")
        b.width, b.segments = biseau, 3
    if niveaux:
        s = objet.modifiers.new("Lissage", "SUBSURF")
        s.levels = s.render_levels = niveaux
    for f in objet.data.polygons:
        f.use_smooth = True
    return objet


def vise(objet, cible=(0, 0, 0)):
    objet.rotation_euler = (Vector(cible) - objet.location).to_track_quat("-Z", "Y").to_euler()
    return objet


def studio(force=1.0, fond=(0.02, 0.025, 0.035), taille=6.0):
    """Trois lumières et un fond coloré."""
    for nom, lieu, watts, couleur in (("Principale", (5, -5, 6), 900, (1, 0.93, 0.85)), ("Douce", (-6, -3, 3), 350, (0.75, 0.86, 1)), ("Contour", (0, 6, 5), 700, (1, 1, 1))):
        o = bpy.data.objects.get(nom)
        if o is None or o.type != "LIGHT":
            o = bpy.data.objects.new(nom, bpy.data.lights.new(nom, "AREA"))
            bpy.context.scene.collection.objects.link(o)
        o.data.energy, o.data.color, o.data.size = watts * force, couleur, taille
        o.location = lieu
        vise(o)
    w = bpy.context.scene.world or bpy.data.worlds.new("Monde")
    bpy.context.scene.world = w
    if w.node_tree is None:
        w.use_nodes = True
    f = next((n for n in w.node_tree.nodes if n.type == "BACKGROUND"), None)
    if f:
        f.inputs[0].default_value = (*fond[:3], 1)


def camera(cible=(0, 0, 0), depuis=(7, -7, 5), focale=50):
    s = bpy.context.scene
    o = s.camera
    if o is None:
        o = bpy.data.objects.new("Caméra", bpy.data.cameras.new("Caméra"))
        s.collection.objects.link(o)
        s.camera = o
    o.location, o.data.lens = depuis, focale
    return vise(o, cible)


def anime(cible, chemin, cles, interpolation="BEZIER", index=-1):
    """anime(cube, "rotation_euler", {1: (0,0,0), 120: (0,0,6.28)}, "LINEAR")"""
    for image, v in cles.items():
        if index >= 0:
            getattr(cible, chemin)[index] = v
        else:
            setattr(cible, chemin, v)
        cible.keyframe_insert(chemin, frame=image, index=index)
    a = cible.animation_data.action
    for couche in a.layers:
        for bande in couche.strips:
            for sac in bande.channelbags:
                for f in sac.fcurves:
                    if f.data_path == chemin:
                        for k in f.keyframe_points:
                            k.interpolation = interpolation


def vue(mode="MATERIAL", par_camera=False):
    """SOLID, MATERIAL ou RENDERED dans toutes les vues 3D."""
    for w in bpy.context.window_manager.windows:
        for z in w.screen.areas:
            if z.type == "VIEW_3D":
                z.spaces.active.shading.type = mode
                if par_camera and bpy.context.scene.camera:
                    z.spaces.active.region_3d.view_perspective = "CAMERA"


def vider():
    """Enlève tous les objets de la scène."""
    for o in list(bpy.context.scene.objects):
        bpy.data.objects.remove(o, do_unlink=True)


KIT = {f.__name__: f for f in (mat, lisse, vise, studio, camera, anime, vue, vider)}


# --- échanges avec l'app ---
def etat():
    s, l = bpy.context.scene, []
    for o in list(s.objects)[:50]:
        m = ", ".join(x.material.name for x in o.material_slots if x.material)
        l.append(f"{o.name} [{o.type}] en ({', '.join(f'{v:.2f}' for v in o.location)}) taille ({', '.join(f'{v:.2f}' for v in o.dimensions)})" + (f" matière {m}" if m else "") + (" (sélectionné)" if o.select_get() else ""))
    actif = bpy.context.view_layer.objects.active
    reste = len(s.objects) - 50
    return f"Mode {bpy.context.mode}, objet actif {actif.name if actif else 'aucun'}, moteur {s.render.engine}, images {s.frame_start} à {s.frame_end} à {s.render.fps} i/s.\nObjets :\n" + ("\n".join(l) or "aucun") + (f"\n… et {reste} autres" if reste > 0 else "")


def _contexte():
    for w in bpy.context.window_manager.windows:
        for z in w.screen.areas:
            if z.type == "VIEW_3D":
                return {"window": w, "screen": w.screen, "area": z, "region": next(r for r in z.regions if r.type == "WINDOW")}
    return {}


def _point(nom):
    with contextlib.suppress(RuntimeError):
        bpy.ops.ed.undo_push(message=nom)


def executer(code):
    """-> (réussi, texte). Une étape dans Ctrl+Z ; en cas d'erreur, la scène revient comme avant."""
    sortie = io.StringIO()
    with bpy.context.temp_override(**_contexte()):
        _point("Avant Claude")
        try:
            with contextlib.redirect_stdout(sortie):
                exec(compile(code, "script", "exec"), {"bpy": bpy, "bmesh": bmesh, "math": math, "random": random, "mathutils": mathutils, "Vector": Vector, **KIT, "__name__": "script"})
            bpy.context.view_layer.update()
            _point("Claude")
            return True, sortie.getvalue()[-3000:]
        except Exception:
            erreur = traceback.format_exc(limit=-2)[-1500:]
            with contextlib.suppress(RuntimeError):
                _point("Claude, raté")
                bpy.ops.ed.undo()
            return False, erreur


def _tour():
    global dernier, signe
    try:
        if time.time() - signe > 1:
            signe = time.time()
            with open(VIVANT, "w") as f:
                f.write(str(os.getpid()))
        if os.path.exists(DEMANDE):
            with open(DEMANDE, encoding="utf-8") as f:
                d = json.load(f)
            os.remove(DEMANDE)
            if d["id"] != dernier and time.time() - d["quand"] < 20:
                dernier = d["id"]
                ok, texte = executer(d["code"]) if d.get("code") else (True, etat())
                with open(REPONSE + ".tmp", "w", encoding="utf-8") as f:
                    json.dump({"id": d["id"], "ok": ok, "texte": texte}, f, ensure_ascii=False)
                os.replace(REPONSE + ".tmp", REPONSE)
    except (OSError, ValueError, KeyError):
        pass
    return 0.1


if not bpy.app.background:
    bpy.app.timers.register(_tour, persistent=True)
