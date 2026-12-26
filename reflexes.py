"""Demandes courantes traduites sans passer par le modèle : réponse immédiate et toujours la même.
Une phrase qui ne correspond pas entièrement à un motif part au modèle."""
import re

import raccourcis
import viser
from regles import COUPER, ma_camera, plat

_AVANT = re.compile(r"^(?:(?:ouais|oui|bon|euh+|heu+|bah|ben|hey|he|eh|ok|okay|allez|alors|du coup|dis(?=,)|dis-moi|vas-y|stp|genre|en fait|et|tiens|"
                    r"(?:tu vois|t'as vu)(?=,)|(?:est[- ]ce que )?tu (?:peux|pourrais)(?: me)?|(?:peux|pourrais)[- ]tu(?: me)?|j(?:e|')\s?(?:veux|voudrais|aimerais) (?:que tu )?|il faut(?:drait)? que tu|faut que tu)\b[\s,]*)+", re.I)
_APRES = re.compile(r"(?:[\s,]*(?:s'il te pla[iî]t|s'te pla[iî]t|stp|merci|genre|et tout|wesh|fr[eé]rot?|maintenant|tout de suite|vite|du coup|en fait|tu vois|t'as vu|tu captes?|t'as capt[eé]|bref|vas-y|pour moi|pour voir|l[aà]|quoi|hein))+$", re.I)
_MOI = r"(?:[- ]moi)?"
_DE = r"(?:de |d'|du |des |sur |avec )"
_NOMBRES = {"zero": 0, "un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "dix": 10, "quinze": 15, "vingt": 20, "trente": 30, "quarante": 40, "cinquante": 50,
            "soixante": 60, "cent": 100, "la moitie": 50, "moitie": 50, "fond": 100, "maximum": 100, "max": 100, "minimum": 5}
_NOMBRES.update({n: i for i, n in enumerate("six sept huit neuf dix onze douze treize quatorze quinze seize".split(), 6)})
_NOMBRES.update({"dix sept": 17, "dix huit": 18, "dix neuf": 19, "quatre vingts": 80, "quatre vingt": 80})
_JOUE = r"(?:re)?(?:mets?|lances?|joues?|regardes?|cherches?|trouves?|ouvres?)" + _MOI
_TITRE = re.compile(r"^(?:une|la|un|le) (?:nouvelle |derni[eè]re |petite )?(?:vid[eé]o|clip|musique|chanson)s? ?" + _DE + "?", re.I)


def _n(s):
    s = plat(s).strip().replace("-", " ").replace(" et ", " ")
    if re.fullmatch(r"\d{1,3}", s):
        return int(s) if int(s) <= 100 else None
    if s in _NOMBRES:
        return _NOMBRES[s]
    for prefixe in ("vingt", "trente", "quarante", "cinquante", "soixante", "quatre vingt"):
        if s.startswith(prefixe + " "):
            unite = _NOMBRES.get(s[len(prefixe) + 1:], 0)
            if 0 < unite < (20 if prefixe in ("soixante", "quatre vingt") else 10):
                return _NOMBRES[prefixe] + unite
    return None


def _vol(app, v):
    app = re.sub(r"^(?:de |d'|du |la |le |l')+", "", (app or "").strip(), flags=re.I)
    return [f"VOLUME {app} | {v}" if app and plat(app) not in ("pc", "ordi", "ordinateur", "son", "volume", "video", "musique") else f"VOLUME {v}"]


_SON = r"(?:un peu )?(?:le |du )?(?:son|volume)"
_VALEUR = r"(?P<n>[\w -]+?)(?: ?%| pour cent)?"
_APP = r"(?: (?:de |d'|du |sur )(?P<app>[\w .'+!-]{2,30}?))?"
MOTIFS = [
    (r"(?:non[, ]+)?(?:laisse tomber|oublie [cç]a|ne fais rien|fais rien|annule tout|stop)", lambda m: ["DIS D'accord, je laisse."]),
    (r"(?:tu m'entends(?: bien)?|tu es l[aà]|t'es l[aà]|[aâ]llo|tu m'[eé]coutes)", lambda m: ["DIS Oui, je t'écoute."]),
    (r"(?:ne )?plus rien entendre|(?:plus de|pas de) son", lambda m: ["VOLUME muet"]),
    (rf"(?:ouvres?|vas?(?: sur)?|lances?|mets?)(?:[- ]moi)? youtube (?:et|puis|pour)(?: tu)? {_JOUE} (?P<q>.+)", lambda m: _video(m["q"])),
    (rf"{_JOUE} (?P<q>.+?) sur youtube", lambda m: _video(m["q"])),
    (rf"(?:re)?(?:mets?|lances?|joues?|regardes?){_MOI} (?:une |la derni[eè]re |un )?(?:nouvelle )?(?:vid[eé]o|clip) {_DE}(?P<q>.+)", lambda m: _video(m["q"])),
    (r"(?:cherches?|recherches?|trouves?)(?:[- ]moi)? (?P<q>.+?) sur (?P<s>google|twitch|tiktok|twitter|x|reddit|amazon|leboncoin|wikip[eé]dia|pinterest|spotify|netflix|github|steam|duckduckgo|google maps|maps|internet)",
     lambda m: [f"CHERCHE {plat(m['s']).replace('google maps', 'maps').replace('internet', 'google')} | {m['q']}"]),
    (r"(?:vas? sur|ouvres?) (?P<s>google|twitch|tiktok|twitter|reddit|amazon|leboncoin|wikip[eé]dia|pinterest|spotify|netflix|github|steam) et (?:cherches?|recherches?|trouves?)(?:[- ]moi)? (?P<q>.+)",
     lambda m: [f"CHERCHE {plat(m['s'])} | {m['q']}"]),
    (rf"(?:mets?|r[eè]gles?|montes?|baisses?|descends?|passes?) {_SON}{_APP} (?:[aà]|au) {_VALEUR}", lambda m: _vol(m["app"], n) if (n := _n(m["n"])) is not None else None),
    (rf"(?:montes?|augmentes?|mets? plus fort) ?{_SON}?{_APP}|(?:mets? )?plus fort|(?:un peu )?plus fort", lambda m: _vol(m["app"], "+15")),
    (rf"(?:baisses?|diminues?|descends?) {_SON}{_APP}|(?:mets? )?moins fort", lambda m: _vol(m["app"], "-15")),
    (rf"(?:coupes?|mutes?|enl[eè]ves?) {_SON}{_APP}|mutes? (?P<b>discord|steam|chrome|spotify)", lambda m: _vol(m["app"] or m["b"], "muet")),
    (rf"(?:remets?|r[eé]actives?|rallumes?) {_SON}{_APP}", lambda m: _vol(m["app"], "son")),
    (r"(?:mets? |met )?(?:en )?pause|(?:mets?|met) (?:la |le )?(?:vid[eé]o|musique|film|son|chanson) (?:en |sur )pause|(?:relances?|reprends?|remets?|continues?) (?:la |le )?(?:vid[eé]o|musique|lecture|film|chanson)",
     lambda m: ["TOUCHE lecture"]),
    (r"(?:mets? |passes? (?:[aà] )?)?(?:la )?(?:musique|chanson|vid[eé]o|piste) (?:suivante|d'apr[eè]s)", lambda m: ["TOUCHE suivant"]),
    (r"(?:remets? |mets? |reviens [aà] )?(?:la )?(?:musique|chanson|vid[eé]o|piste) (?:pr[eé]c[eé]dente|d'avant)", lambda m: ["TOUCHE precedent"]),
    (r"(?:ouvres?|mets?) (?:un )?(?:nouvel|nouveau) onglet|nouvel onglet", lambda m: ["TOUCHE ctrl+t"]),
    (r"fermes? (?:l'|cet |mon )onglet", lambda m: ["TOUCHE ctrl+w"]),
    (r"(?:r[eé]ouvres?|rouvres?|remets?) (?:l'|le dernier |mon )onglet(?: ferm[eé])?", lambda m: ["TOUCHE ctrl+maj+t"]),
    (r"(?:passes? [aà] |vas? [aà] |change d')?(?:l')?onglet(?: suivant| d'apr[eè]s)?", lambda m: ["TOUCHE ctrl+tab"]),
    (r"(?:passes? [aà] |vas? [aà] |reviens [aà] )?(?:l')?onglet (?:pr[eé]c[eé]dent|d'avant)", lambda m: ["TOUCHE ctrl+maj+tab"]),
    (r"(?:reviens|retournes?|vas?) (?:en arri[eè]re|[aà] la page (?:d'avant|pr[eé]c[eé]dente))|page pr[eé]c[eé]dente", lambda m: ["TOUCHE alt+gauche"]),
    (r"(?:descends?|vas?|d[eé]files?) (?:tout en bas|[aà] la fin)(?: de la page)?|tout en bas", lambda m: ["TOUCHE fin"]),
    (r"(?:remontes?|montes?|vas?|reviens) (?:tout en haut|au d[eé]but)(?: de la page)?|tout en haut", lambda m: ["TOUCHE debut"]),
    (r"(?:cliques?|appuies?|tapes?|fais)(?: sur)? (?:la touche )?(?P<t>entr[eé]e|[eé]chap|espace|tab|suppr)|valides?", lambda m: [f"TOUCHE {plat(m['t'] or 'entree')}"]),
    (r"(?:sors|quittes?|enl[eè]ves?|arr[eê]tes?) (?:du |le )?plein [eé]cran", lambda m: ["TOUCHE echap"]),
    (r"(?:copies?)(?: [cç]a| la s[eé]lection| le texte)", lambda m: ["TOUCHE ctrl+c"]), (r"(?:colles?)(?: [cç]a| ici)?", lambda m: ["TOUCHE ctrl+v"]),
    (r"(?:s[eé]lectionnes?) tout", lambda m: ["TOUCHE ctrl+a"]), (r"annules? (?:[cç]a|la derni[eè]re action)|ctrl z", lambda m: ["TOUCHE ctrl+z"]),
    (r"zoomes?(?: un peu)?", lambda m: ["TOUCHE ctrl+plus"]), (r"d[eé]zoomes?(?: un peu)?", lambda m: ["TOUCHE ctrl+moins"]),
    (r"(?:retournes?|reviens|repasses?|vas?|remets?)(?:[- ]moi)? (?:sur |[aà] |dans )?(?:la |l')?(?P<x>fen[eê]tre|appli(?:cation)?) (?:d'avant|pr[eé]c[eé]dente)|(?:retournes?|reviens) (?:o[uù] j'[eé]tais|[aà] ce que je faisais)|change de fen[eê]tre|alt tab",
     lambda m: ["VA precedente"]),
    (r"(?:cherches?|recherches?|trouves?)(?:[- ]moi)? (?:le mot )?(?P<q>.+?) (?:sur|dans) (?:la |le |cette |ce |cet )?(?:page|conversation|conv|discussion|document|salon|chat)", lambda m: ["TOUCHE ctrl+f", f"DICTE {m['q']}"]),
    (r"(?:actualises?|recharges?|rafra[iî]chis?)(?: la page)?", lambda m: ["TOUCHE f5"]),
    (r"(?:descends?|d[eé]files?)(?: (?:un peu|plus bas|en bas|la page|vers le bas))*|plus bas", lambda m: ["DEFILE bas"]),
    (r"(?:remontes?|montes? (?:la page|en haut|un peu|plus haut))(?: un peu| la page)?|plus haut", lambda m: ["DEFILE haut"]),
    (r"(?:mets?|lances?|passes?)?(?: ?(?:la vid[eé]o|[cç]a))? ?en plein [eé]cran", lambda m: ["TOUCHE f11"]),
    (r"(?:fais|prends?|prendre)(?:[- ]moi)? (?:une )?(?:capture|screen(?:shot)?|photo)(?: (?:d'|de l'|de mon )[eé]cran)?|capture d'[eé]cran", lambda m: ["CAPTURE", "DIS Capture faite, elle est dans Images."]),
    (r"(?:mets?|lances?|d[eé]marres?)(?:[- ]moi)? (?:un )?(?:minuteur|timer|chrono) (?:de |d'|pour |sur )?(?P<d>(?:\d+|une?|dix|cinq|quinze|vingt|trente|deux|trois) ?(?:h|min|s)\w*(?: ?\d+)?)(?: (?:pour|de) (?P<q>.+))?",
     lambda m: _minuteur(m["d"], m["q"])),
    (r"(?:rappelles?|pr[eé]viens)[- ]moi dans (?P<d>(?:\d+|une?|dix|cinq|quinze|vingt|trente|deux|trois) ?(?:h|min|s)\w*(?: ?\d+)?)(?: (?:de |d'|pour |que )(?P<q>.+))?", lambda m: _minuteur(m["d"], m["q"])),
    (r"(?:annules?|arr[eê]tes?|stoppes?) (?:le |les |mon )?(?:minuteur|timer|chrono)s?", lambda m: ["MINUTEUR annule"]),
    (r"annules? (?:l'extinction|le red[eé]marrage)", lambda m: ["PC annule", "DIS C'est annulé."]),
    (r"(?:affiches?|montres?|vas? sur)(?:[- ]moi)? le bureau|(?:r[eé]duis|minimises?) tout", lambda m: ["FENETRE bureau"]),
    (r"(?P<a>fermes?|quittes?|r[eé]duis|minimises?|agrandis|maximises?) (?:la |cette |l'|le )?(?:fen[eê]tre|page|[cç]a)", lambda m: [f"FENETRE {_action(m['a'])}"]),
    (r"(?P<a>fermes?|quittes?|r[eé]duis|minimises?|agrandis|maximises?) (?P<t>(?!l'|la |le |les |tout|mon |ma )[\w+!.' -]{3,30})", lambda m: [f"FENETRE {_action(m['a'])} {m['t']}"]),
    (r"mets? (?:(?:la |cette )fen[eê]tre|(?P<t>[\w+!. -]{3,25}?)) (?:[aà] c[oô]t[eé] )?(?:[aà] )(?P<c>gauche|droite)", lambda m: [f"FENETRE {m['c'].lower()} {m['t'] or ''}".strip()]),
    (rf"(?:mets?|r[eè]gles?|montes?|baisses?) la luminosit[eé] (?:[aà]|au) {_VALEUR}", lambda m: [f"LUMINOSITE {n}"] if (n := _n(m["n"])) is not None else None),
    (r"(?P<s>montes?|augmentes?|baisses?|diminues?) la luminosit[eé]", lambda m: [f"LUMINOSITE {'+20' if plat(m['s'])[0] in 'ma' else '-20'}"]),
    (r"(?:il est )?quelle heure(?: est[- ]il| il est)?", lambda m: ["HEURE"]),
    (r"verrouilles? (?:le |mon |l')?(?:pc|ordi(?:nateur)?|[eé]cran|session)", lambda m: ["PC verrouille"]),
    (r"(?:[eé]teins|arr[eê]tes?) (?:le |mon |l')?(?:pc|ordi(?:nateur)?)", lambda m: ["PC eteins"]),
    (r"red[eé]marres? (?:le |mon |l')?(?:pc|ordi(?:nateur)?)", lambda m: ["PC redemarre"]),
    (r"mets? (?:le |mon |l')?(?:pc|ordi(?:nateur)?) en veille", lambda m: ["PC veille"]),
    (r"(?:notes?|[eé]cris (?:une |dans mes )notes?)(?: que| de)? ?:? (?P<q>.{4,})", lambda m: [f"NOTE {m['q']}", "DIS C'est noté."]),
]
MOTIFS = [(re.compile(r, re.I), f) for r, f in MOTIFS]


def _action(a):
    a = plat(a)
    return "fermer" if a[0] in "fq" else "agrandir" if a.startswith(("agr", "max")) else "reduire"


def _video(q):
    q = _TITRE.sub("", q.strip()).strip()
    return [f"VIDEO {q}"] if len(q) > 1 and plat(q) not in ("ca", "la", "le", "la video", "une video") else None


def _minuteur(d, q):
    d = re.sub(r"^[a-z]+", lambda m: str(_NOMBRES.get(plat(m[0]), m[0])), d.strip(), flags=re.I)
    return [f"MINUTEUR {d}" + (f" | {q}" if q else "")]


# À l'oreille, « reviens » et « revient » sont pareils, comme « mets » et « mais » ; et on dit aussi « tu peux ouvrir… ».
_FORMES = {"ouvrir": "ouvre", "ouvrent": "ouvre", "rouvrir": "rouvre", "lancer": "lance", "relancer": "relance", "mettre": "mets", "remettre": "remets", "aller": "va", "allez": "va", "cliquer": "clique", "cliqué": "clique",
           "fermer": "ferme", "fermé": "ferme", "réduire": "réduis", "réduit": "réduis", "agrandir": "agrandis", "agrandit": "agrandis", "chercher": "cherche", "couper": "coupe", "coupé": "coupe", "appuyer": "appuie",
           "écrire": "écris", "écrit": "écris", "éteindre": "éteins", "éteint": "éteins", "renommer": "renomme", "basculer": "bascule", "noter": "note", "baisser": "baisse", "baissé": "baisse", "monter": "monte", "monté": "monte",
           "descendre": "descends", "revenir": "reviens", "revient": "reviens", "retourner": "retourne", "retourné": "retourne", "retournez": "retourne", "repasser": "repasse", "montrer": "montre", "afficher": "affiche", "jouer": "joue"}
_FORME = "(?P<v>" + "|".join(_FORMES) + r")(?![\w'])"
_TEXTE_LIBRE = re.compile(r"(?:[eé]cris|tape|marque|dicte|note|dis|r[eé]ponds|envoie|cherche|rappelle|traduis)\b", re.I)
_REPRISE = re.compile(r"[\s,.…]+(?:(?:e|euh+|eux|heu+|ah|mais)[\s,]+)*(?:non(?:[\s,]+(?:en fait|plut[oô]t))?|je veux dire|enfin plut[oô]t)[\s,]+", re.I)
_MAIS = re.compile(r"^mais(?=[- ](?:moi|le|la|les|l'|un|une|du|des)\b)(?! (?:la|le) (?:non|si)\b)", re.I)


def corriger_reprise(phrase):
    """Ne retenir que la dernière commande explicite, jamais modifier le contenu d'une dictée."""
    if _TEXTE_LIBRE.match(_redresser(_AVANT.sub("", phrase))):
        return phrase
    for m in reversed(list(_REPRISE.finditer(phrase))):
        debut = phrase[:m.start()]
        if not re.match(rf"^{_VERBE}\b", _redresser(_MAIS.sub("mets", _AVANT.sub("", debut))), re.I):
            continue
        fin = re.sub(r"\s+plut[oô]t$", "", phrase[m.end():], flags=re.I)
        if re.fullmatch(r"(?:finalement[, ]+)?(?:laisse(?: tomber)?|oublie(?: [cç]a)?|ne fais rien|fais rien|annule(?: tout)?|stop)", fin, re.I):
            return "laisse tomber"
        if re.match(rf"^{_VERBE}\b", _redresser(_AVANT.sub("", fin)), re.I):
            return fin
        volume = re.fullmatch(r"(.+\b(?:volume|son|luminosit[eé])(?: (?:de |du |d'|sur )[\w.' -]+?)?) [aà] [\w %-]+", debut, re.I)
        valeur = re.fullmatch(rf"(?:[aà] )?{_VALEUR}", fin, re.I)
        if volume and valeur and _n(valeur["n"]) is not None:
            return f"{volume[1]} à {valeur['n']}"
        cible = re.fullmatch(r"((?:ouvre|lance|d[eé]marre|retourne sur|reviens sur) )[^,.]+", _redresser(debut), re.I)
        if cible and re.fullmatch(r"[\w' -]{2,40}", fin):
            return cible[1] + fin
    return phrase


def _redresser(p):
    """Remet à l'impératif le verbe qui commence la phrase, et ceux qui suivent « et », sauf dans un texte à écrire tel quel."""
    change = lambda m: (m["d"] or "") + _FORMES[m["v"].lower()]
    p = re.sub("^(?P<d>)" + _FORME, change, p, flags=re.I)
    return p if _TEXTE_LIBRE.match(p) else re.sub(r"(?P<d>\b(?:et|puis|ensuite) )" + _FORME, change, p, flags=re.I)


def nettoyer(phrase):
    p = corriger_reprise(re.sub(r"\s+", " ", phrase.replace("’", "'")).strip(" .!?,…"))
    p = _AVANT.sub("", p)
    p = re.sub(r"^(?:dire|me dire) (?=combien|comment|qui|quand|pourquoi|quel|ce que|si |c'est|o[uù] )", "", p, flags=re.I)
    p = _MAIS.sub("mets", p)
    p = _redresser(p)
    return p if _TEXTE_LIBRE.match(p) else _APRES.sub("", p).strip(" .!?,…")


_VERBE = (r"(?:(?:r[eé])?ouvre|(?:re)?lance|d[eé]marre|(?:re)?mets?|vas?|clique|appuie|[eé]cris|tape|(?:re)?cherche|trouve|ferme|quitte|baisse|(?:re)?monte|descends?|d[eé]file|retourne|reviens|repasse|coupe|r[eé]duis|"
          r"agrandis|fais|dis|envoie|r[eé]ponds|lis|r[eé]sume|note|rappelle|pr[eé]viens|copie|colle|passe|regarde|choisis|s[eé]lectionne|prends|supprime|efface|valide|(?:d[eé]s)?active|(?:re)?joue|explique|traduis|donne|montre|"
          r"affiche|enregistre|[eé]teins|verrouille|red[eé]marre|actualise|recharge|arr[eê]te|ajoute|t[eé]l[eé]charge|partage|rejoins|raccroche)s?")
_COUPE = re.compile(rf"(?:,? (?:et puis|et apr[eè]s|et ensuite|puis|ensuite|apr[eè]s|et)(?: tu)? |, )(?={_VERBE}\b)", re.I)
_ARTICLE = r"(?:le jeu |l'appli(?:cation)? |le site |le logiciel |le navigateur |mon |ma |mes |les |le |la |l')?"
_OUVRE = re.compile(rf"(?:ouvres?|lances?|d[eé]marres?|vas? sur|vas? dans|mets?){_MOI} {_ARTICLE}(?P<n>.{{2,40}})", re.I)
_RETOUR = re.compile(rf"(?:retournes?|reviens|repasses?|bascules?|rebascules?|remets?|passes?|vas?|ram[eè]nes?|affiches?|montres?|switche?s?|rouvres?|r[eé]ouvres?){_MOI} (?:sur |dans |[aà] |vers |au )?{_ARTICLE}(?P<n>.{{2,50}})", re.I)
_CLIC = re.compile(rf"(?P<d>double[- ]?cliques?|cliques?|clics?|appuies?|appuyes?|s[eé]lectionnes?|choisis|coches?|d[eé]coches?|lances?|prends|regardes?|vas?|ouvres?|rentres?|entres?|rejoins|mets?){_MOI}(?: voir)? (?:(?:sur|dans|[aà]|au) )?(?P<n>.{{2,60}})", re.I)
_BASCULE = re.compile(r"(?:coupes?|mutes?|d[eé]mutes?|(?:r[eé]|d[eé]s)?actives?|remets?|allumes?|[eé]teins|enl[eè]ves?|arr[eê]tes?) (?:mon |ma |le |la )(?P<n>micro|casque|cam[eé]ra|cam|sourdine)", re.I)
_ECRIS_DANS = re.compile(r"(?:[eé]cris|tapes?|marques?|mets?|saisis)(?:[- ]moi)? (?P<t>.+) (?:dans|sur) (?P<n>.{3,40})", re.I)
_MESSAGE = re.compile(r"(?:[eé]cris|tapes?|marques?|envoies?|dis|r[eé]ponds)(?:[- ](?:leur|lui|moi))? (?:un message |en commentaire |dans le chat )?(?P<t>.+?)(?P<ou> (?:[aà] tout le monde|[aà] tous|aux autres|dans le (?:chat|salon|tchat)|en (?:message|commentaire)|dans les commentaires))?", re.I)
_CHERCHE = re.compile(r"(?:re)?(?:cherches?|trouves?)(?:[- ]moi)? (?:(?:les|des|un|une|le|la) (?:fichiers?|musiques?|chansons?|messages?) (?:de |d')?)?(?P<q>.{2,60})", re.I)
_QUESTION = re.compile(r"^(c'est (quoi|qui|quand|ou)|qui |quel|combien|pourquoi|comment (on |ca |dit|tu )|qu'est[- ]ce|est[- ]ce que (c'est|il y a)|(il|elle|elles|ils|j'ai|y a|t'as|ca) .*\b(quoi|combien|quel\w*|qui)\b|ca (fait|veut dire|dit) |a quelle heure|t'en penses|tu penses|explique|raconte|traduis)")
_ACTUEL = re.compile(r"\b(aujourd'hui|demain|hier|ce soir|cette semaine|meteo|temps|pleu\w*|prix|coute|score|match|resultats?|gagne|horaires?|ouvert|ferme|actualites?|actu|sorti\w*|sort|bourse|cours|itineraire|trajet|resto\w*|20[2-9]\d)\b")
_RENOMME = re.compile(r"renommes? (?:le |la |les |mon |ma |mes |ce |cette |l')?(?:fichier )?(?P<n>.+?)(?: en (?P<t>.+))?", re.I)
_RACCROCHE = re.compile(r"raccroches?|(?:quittes?|sors) (?:du |de )?(?:l'|le |la )?(?:salon )?(?:vocal|appel|call|voc)", re.I)
_ENCORE = re.compile(r"(?:encore(?: une fois| un peu)?|continues?|refais(?:[- ]le)?|pareil|la m[eê]me)", re.I)
_CAMERA = re.compile(r"(?:(?:mets?|affiche|montre|agrandis|ouvre|passe)(?:[- ]moi)?(?: en (?:plein [eé]cran|grand))? |non[, ]+)?(?:la )?cam(?:[eé]ra)? (?:de |d')(.+?)(?: en (?:plein [eé]cran|grand))?", re.I)

_COTE = r"(?: (?:de (?:mon|ton) c[oô]t[eé]|chez (?:moi|toi)|pour moi|en local|localement|juste pour moi))?"
_AUTRE_CAMERA = re.compile(r"(?:(?:d[eé]sactiv|coup|enl[eè]v|retir|cach|masqu|vir|arr[eê]t|(?:r[eé])?activ|r[eé]affich|r?allum)(?:es?|er|ez)|[eé]teins|[eé]teindre|remets?|remettre)" + _COTE +
                           r" (?:la |sa )?(?:cam(?:[eé]ra)?|webcam|vid[eé]o) (?:de |d'|[aà] )(?P<n>.{2,30}?)" + _COTE, re.I)
_AUTRE_MUET = re.compile(r"(?:d[eé])?mut(?:es?|er|ez)" + _COTE + r"(?: local)? (?:la photo de profil de )?(?P<n>.{2,30}?)" + _COTE, re.I)

_ECRAN = re.compile(r"[, ]*(?:sur|[aà]|vers|dans) (?:le |mon |ma |l')?(?:(?P<deux>(?:2|deux)(?:e|[eè]me|i[eè]me)|second|(?=[eé]cran (?:2|deux|secondaire)))|(?P<un>premier|1er|(?=[eé]cran (?:1|un|principal)))|(?P<autre>autre)|"
                    r"(?=[eé]cran de (?P<cote>gauche|droite))) ?[eé]cran(?: (?:2|deux|secondaire|1|un|principal|de gauche|de droite))?$", re.I)
_DEPLACE = re.compile(r"(?:(?:re)?mets?|(?:re)?mettre|passes?|passer|envoies?|envoyer|d[eé]plac(?:es?|er)|boug(?:es?|er)|d[eé]cal(?:es?|er)|balances?|affiches?|vas?|bascules?|fous)[- ]?(?:moi )?(?P<n>.*)", re.I)


def _vers_ecran(p, ecran):
    """« mets Discord sur mon deuxième écran » -> ordres, [] si le cerveau doit d'abord ouvrir quelque chose, None s'il n'est pas question d'écran."""
    m = _ECRAN.search(p)
    if not m or re.match(r"(?:[eé]cris|tape|marque|dicte|note|dis|r[eé]ponds|cherche|rappelle|traduis)\b", p, re.I):
        return None
    but = "ecran2" if m["deux"] is not None else "ecran1" if m["un"] is not None else "ecran_autre" if m["autre"] else "ecran_" + m["cote"].lower()
    d = _DEPLACE.fullmatch(p[:m.start()].strip())
    if not d:
        return []
    n = d["n"].strip(" -")
    if re.fullmatch(r"|[cç]a|tout [cç]a|l[ea]|(?:la |cette |ma )?(?:fen[eê]tre|page|appli)", n, re.I):
        return [f"FENETRE {but}"]
    return [f"FENETRE {but} {n}"] if viser.fenetre(n, ecran.fenetres) else []


class Vide:
    elements, fenetres = (), ()


def segments(phrase):
    """« baisse le son et ouvre Discord » -> deux demandes. On ne coupe que devant un verbe : « chats et chiens » reste entier."""
    p = nettoyer(phrase)
    if _motif(p) or _TEXTE_LIBRE.match(p):
        return [p]
    return [b for b in (nettoyer(x) for x in _COUPE.split(p)) if b]


def dictee(phrase):
    """Un « dicte » explicite délimite du texte littéral, ponctuation comprise."""
    m = re.fullmatch(r"dicte\b[\s,:]+(.+)", _AVANT.sub("", phrase.strip()), re.I)
    if m:
        return m[1].strip()


def un(p, connu=lambda nom: False, ecran=Vide, derniers=()):
    """Une demande -> liste d'ordres, ou None si elle demande de réfléchir. `connu(nom)` : appli, site ou dossier certain."""
    if _ENCORE.fullmatch(p):
        return list(derniers) or None
    r = raccourcis.personnelles(p) or raccourcis.trouver(p, ecran)
    if r:
        return r
    r = _vers_ecran(p, ecran)
    if r is not None:
        return r or None
    r = _motif(p)
    if r:
        return r
    if re.fullmatch(r"(?:montre|affiche|ouvre|descends? (?:vers|jusqu'[aà]))(?:[- ]moi)? (?:les|aux) commentaires", p, re.I):
        cible = viser.element("commentaires", ecran.elements)
        if cible:
            return [f"CLIC {cible.id}"]
        if "youtube" in plat(getattr(ecran, "titre", "")):
            return ["DEFILE bas"]
    if re.fullmatch(r"(?:mets?|joue)(?:[- ]la| la musique| le morceau)? en boucle", p, re.I):
        cible = viser.element("enable repeat", ecran.elements) or viser.element("activer la répétition", ecran.elements)
        if cible:
            return [f"CLIC {cible.id}"]
    if getattr(ecran, "proc", "").lower() == "discord":
        m = _AUTRE_CAMERA.fullmatch(p) or _AUTRE_MUET.fullmatch(p)
        if m and not re.match(r"(?:moi|mon|ma|mes|le|la|l'|discord|toi)\b", m["n"], re.I):
            if not viser.personnes(m["n"], ecran.elements):
                return None  # le cerveau cherchera autrement
            camera = m.re is _AUTRE_CAMERA
            coupe = COUPER.search(plat(p)) if camera else not plat(p).startswith("dem")
            return [f"MENU {m['n']} | {'camera' if camera else 'micro'} | {'coupe' if coupe else 'remet'}"]
    m = _CAMERA.fullmatch(p)
    if m:
        # Le bouton générique « Turn On Camera » commande notre caméra. Il ne désigne jamais un participant.
        nom = plat(m[1]).strip()
        def correspond(e):
            mots = re.findall(r"[\w.-]+", plat(e.nom))
            return nom in mots or (len(nom) >= 3 and any(viser.proche(nom, mot) == 1 for mot in mots))
        candidats = [e for e in ecran.elements if correspond(e)]
        if not candidats:
            return [f"DIS Je ne vois pas {m[1]}. Quel nom apparaît sur la caméra ?"]
        plein = [e for e in candidats if e.id >= 0 and re.search(r"\b(?:plein ecran|full ?screen)\b", plat(e.nom))]
        if len(plein) == 1 and re.search(r"plein [eé]cran|en grand|agrandis", p, re.I):
            return [f"CLIC {plein[0].id}"]
        if not any(re.search(r"\b(?:camera|cam|video|webcam|stream)\b", plat(e.nom)) for e in candidats):
            return [f"DIS Je vois {m[1]}, mais je ne distingue pas sa caméra."]
    m = _OUVRE.fullmatch(p)
    if m and connu(m["n"]) and not p.lower().startswith("met"):
        return [f"OUVRE {m['n']}"]
    m = _CLIC.fullmatch(p)
    if m:
        e = viser.rang(m["n"], ecran.elements) or viser.element(m["n"], ecran.elements)
        if e:
            # Dans l'explorateur, « ouvre la facture » veut un double clic.
            fichier = e.type == "ListItem" and viser.FICHIER.search(e.nom) and not re.match(r"(?:cliq|clic|s[eé]lec)", m["d"], re.I)
            return [f"{'DOUBLE' if fichier or m['d'].lower().startswith('double') else 'CLIC'} {e.id}"]
    r = _saisie(p, ecran)
    if r:
        return r
    m = _BASCULE.fullmatch(p)
    if m:
        e = viser.element(m["n"], ecran.elements)
        deja = e and ma_camera(e.nom, p)
        if deja:
            return [f"DIS Ta caméra est déjà {'éteinte. Tu parles de celle de qui ?' if 'éteinte' in deja else 'allumée.'}"]
        return [f"CLIC {e.id}"] if e else None
    if _RACCROCHE.fullmatch(p):
        e = viser.element("raccrocher", ecran.elements)
        return [f"CLIC {e.id}"] if e else None
    m = _RENOMME.fullmatch(p)
    if m:
        e = viser.element(m["n"], [x for x in ecran.elements if x.type == "ListItem" and viser.FICHIER.search(x.nom)])
        return [f"CLIC {e.id}", "TOUCHE f2", *([f"DICTE {m['t']}", "TOUCHE entree"] if m["t"] else [])] if e else None
    m = _RETOUR.fullmatch(p)
    if m:
        if getattr(ecran, "proc", "").lower() == "explorer":
            dossier = re.fullmatch(r"(.+?) dans (?:les fichiers|l'explorateur(?: de fichiers)?)", m["n"], re.I)
            if dossier:
                e = viser.element(dossier[1], [x for x in ecran.elements if x.type == "TreeItem"])
                if e:
                    return [f"CLIC {e.id}"]
        if viser.fenetre(m["n"], ecran.fenetres[1:]):
            return [f"VA {m['n']}"]
        e = viser.element(m["n"], ecran.elements)
        if e or connu(m["n"]) or viser.fenetre(m["n"], ecran.fenetres):
            return [f"CLIC {e.id}" if e else f"VA {m['n']}"]
    return None


def _saisie(p, ecran):
    """« écris bonjour dans la recherche », « dis bonsoir à tout le monde », « cherche Gims » dans l'appli affichée."""
    m = _ECRIS_DANS.fullmatch(p)
    if m:
        e = viser.element(m["n"], ecran.elements, "champ") or (viser.champ(ecran.elements, viser.CHERCHER) if re.search("recherche", m["n"], re.I) else None)
        if e and e.type in ("Edit", "ComboBox"):
            return [f"ECRIS {e.id} | {m['t']}"]
    m = _MESSAGE.fullmatch(p)
    e = viser.champ(ecran.elements, viser.MESSAGE) if m else None
    # « réponds-lui que j'arrive » demande de reformuler : au modèle.
    if e and (m["ou"] or p.lower().startswith(("écris", "ecris", "tape", "marque"))) and not re.match(r"(?:que |qu'|si |[aà] |un |une |le |la |les )", m["t"], re.I):
        ordres = [f"ECRIS {e.id} | {m['t']}"]
        if p.lower().startswith(("envoie", "dis", "réponds", "reponds")):
            ordres.append("TOUCHE entree")
        return ordres
    m = _CHERCHE.fullmatch(p)
    e = viser.champ(ecran.elements, viser.CHERCHER) if m and getattr(ecran, "proc", "").lower() not in viser.NAVIGATEURS else None
    if e and not re.match(r"(?:mon|ma|mes|moi|le|la|les|o[uù]|comment|qui|un|une) ", m["q"], re.I):
        return [f"ECRIS {e.id} | {m['q']}", "TOUCHE entree"]
    return None


def question(phrase):
    """"savoir" : la réponse tient en une phrase, aucune action permise. "chercher" : il faut une information du jour. None : c'est une demande."""
    p = plat(nettoyer(phrase))
    if not (_QUESTION.search(p) or re.match(r"^(?:comment |ou (?:est|sont)|quand |ce que |tu (?:sais|connais) |ca veut dire )", p)
            or (not re.match(rf"^{_VERBE}\b", p, re.I) and re.search(r"\b(?:combien|quand|ou pas|a quelle heure)\b", p))):
        return None
    return "chercher" if _ACTUEL.search(p) else "savoir"


def en_suspens(texte):
    """Un blanc après une hésitation ou une amorce n'est probablement pas la fin de la demande."""
    p = plat(texte).strip(" .?!…,")
    return not p or bool(re.search(
        r"\b(?:euh+|heu+|bah|ben|attends?|non plutot|en fait|du coup|genre|tu peux|tu pourrais|je veux|je voudrais|"
        r"est[- ]ce que|est[- ]ce que tu|le|la|les|un|une|mes|mon|ma|en|sur|dans|a|de|du|des|pour|avec|et|puis|que|"
        r"ouvre|lance|cherche|mets|mettre|ecris|dicte|clique|montre[- ]moi|dis[- ]moi|j'aimerais|je veux dire)$", p))


def trouver(phrase, connu=lambda nom: False, ecran=Vide):
    """Tous les ordres d'une phrase si chaque morceau est compris, sinon None."""
    tous = [un(s, connu, ecran) for s in segments(phrase)]
    return [o for t in tous for o in t] if tous and all(tous) else None


def immediat(phrase):
    """Vrai si la demande est complète et ne peut pas avoir de suite : inutile d'attendre la fin du silence."""
    if raccourcis.personnelles(nettoyer(phrase)) or raccourcis.apprise(phrase):
        return True
    r = _motif(nettoyer(phrase))
    return bool(r) and all(o.split(" ")[0] in ("VOLUME", "TOUCHE", "DEFILE", "HEURE", "CAPTURE", "LUMINOSITE") for o in r)


def sans_ecran(p):
    """Seuls les motifs indépendants de la fenêtre peuvent éviter sa lecture."""
    ordres = None if _ECRAN.search(p) else _motif(p)
    return bool(ordres) and all(o.split()[0] in ("DIS", "HEURE", "VOLUME", "LUMINOSITE", "MINUTEUR", "NOTE") for o in ordres)


def _motif(p):
    for motif, f in MOTIFS:
        m = motif.fullmatch(p)
        if m:
            r = f(m)
            if r:
                return r
    return None
