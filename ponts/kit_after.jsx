// Raccourcis offerts aux scripts After Effects.
function comp(nom, largeur, hauteur, duree, ips) {
    var c = app.project.activeItem;
    if (!nom && c && c instanceof CompItem) return c;
    c = app.project.items.addComp(nom || "Claude", largeur || 1920, hauteur || 1080, 1, duree || 8, ips || 30);
    c.openInViewer();
    return c;
}
function cles(prop, liste, doux) {
    for (var i = 0; i < liste.length; i++) prop.setValueAtTime(liste[i][0], liste[i][1]);
    if (doux === false) return prop;
    for (var k = 1; k <= prop.numKeys; k++) {
        var n = 1;
        if (prop.propertyValueType === PropertyValueType.TwoD) n = 2;
        if (prop.propertyValueType === PropertyValueType.ThreeD) n = 3;
        var e = [];
        for (var j = 0; j < n; j++) e.push(new KeyframeEase(0, 75));
        prop.setTemporalEaseAtKey(k, e, e);
    }
    return prop;
}
function tr(calque, nom) { return calque.property("ADBE Transform Group").property("ADBE " + nom); }
function effet(calque, nom) { return calque.property("ADBE Effect Parade").addProperty(nom); }
function texte(c, contenu, taille, couleur, police) {
    var t = c.layers.addText(contenu), p = t.property("ADBE Text Properties").property("ADBE Text Document"), d = p.value;
    d.resetCharStyle(); d.fontSize = taille || 140; d.applyFill = true; d.fillColor = couleur || [0.95, 0.95, 0.93];
    if (police) d.font = police;
    d.justification = ParagraphJustification.CENTER_JUSTIFY;
    p.setValue(d);
    var r = t.sourceRectAtTime(0, false);
    tr(t, "Anchor Point").setValue([r.left + r.width / 2, r.top + r.height / 2]);
    tr(t, "Position").setValue([c.width / 2, c.height / 2]);
    return t;
}
function fond(c, couleur) { var s = c.layers.addSolid(couleur || [0.06, 0.09, 0.12], "Fond", c.width, c.height, 1); s.moveToEnd(); return s; }
function etat() {
    var c = app.project.activeItem, l = ["Projet : " + app.project.numItems + " éléments, After Effects " + app.version];
    if (!(c && c instanceof CompItem)) return l[0] + ". Aucune composition active.";
    l.push("Composition active « " + c.name + " », " + c.width + "x" + c.height + ", " + c.duration.toFixed(2) + " s, " + c.frameRate + " i/s, curseur à " + c.time.toFixed(2) + " s. Calques :");
    for (var i = 1; i <= Math.min(40, c.numLayers); i++) { var k = c.layer(i); l.push(i + ". " + k.name + (k.selected ? " (sélectionné)" : "") + " de " + k.inPoint.toFixed(2) + " à " + k.outPoint.toFixed(2) + " s"); }
    return l.join("\n");
}
