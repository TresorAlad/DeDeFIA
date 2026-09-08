#!/usr/bin/env python3
"""Génère une présentation PowerPoint courte et visuelle pour ƉEƉE."""

from pathlib import Path
from xml.sax.saxutils import escape
import zipfile


OUTPUT = Path("/home/tresor/dede/DEDE_Presentation_Pitch.pptx")

W = 13.333
H = 7.5
EMU = 914400

BG = "0E1512"
SURFACE = "161D1B"
SURFACE_2 = "242C29"
MINT = "5FFBD6"
MINT_DARK = "006B58"
BLUE = "5BA8FF"
WHITE = "FFFFFF"
TEXT = "DDE4E0"
MUTED = "A9B8B2"
PINK = "FF5470"
AMBER = "F7B955"


def emu(value):
    return int(value * EMU)


def tx(text, size=20, color=TEXT, bold=False, font="Aptos", align="l"):
    safe = escape(str(text))
    return (
        f'<a:p><a:pPr algn="{align}"/>'
        f'<a:r><a:rPr lang="fr-FR" sz="{size * 100}"'
        f' b="{1 if bold else 0}" dirty="0" smtClean="0">'
        f'<a:solidFill><a:srgbClr val="{color}"/></a:solidFill>'
        f'<a:latin typeface="{font}"/></a:rPr><a:t>{safe}</a:t></a:r>'
        f'<a:endParaRPr lang="fr-FR" sz="{size * 100}"/></a:p>'
    )


def shape(
    idx,
    name,
    x,
    y,
    w,
    h,
    fill=SURFACE,
    line=None,
    radius=True,
    text="",
    size=20,
    color=TEXT,
    bold=False,
    align="l",
    valign="ctr",
    margin=0.16,
):
    geom = "roundRect" if radius else "rect"
    line_xml = (
        f'<a:ln w="12700"><a:solidFill><a:srgbClr val="{line}"/></a:solidFill></a:ln>'
        if line
        else '<a:ln><a:noFill/></a:ln>'
    )
    text_xml = ""
    if text:
        paragraphs = "".join(
            tx(part, size=size, color=color, bold=bold, align=align)
            for part in str(text).split("\n")
        )
        text_xml = (
            f'<p:txBody><a:bodyPr wrap="square" anchor="{valign}"'
            f' lIns="{emu(margin)}" rIns="{emu(margin)}"'
            f' tIns="{emu(margin)}" bIns="{emu(margin)}"/>'
            f'<a:lstStyle/>{paragraphs}</p:txBody>'
        )
    return (
        f'<p:sp><p:nvSpPr><p:cNvPr id="{idx}" name="{escape(name)}"/>'
        f'<p:cNvSpPr txBox="{1 if text else 0}"/><p:nvPr/></p:nvSpPr>'
        f'<p:spPr><a:xfrm><a:off x="{emu(x)}" y="{emu(y)}"/>'
        f'<a:ext cx="{emu(w)}" cy="{emu(h)}"/></a:xfrm>'
        f'<a:prstGeom prst="{geom}"><a:avLst/></a:prstGeom>'
        f'<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill>{line_xml}</p:spPr>'
        f'{text_xml}</p:sp>'
    )


def text_box(
    idx,
    name,
    x,
    y,
    w,
    h,
    text,
    size=20,
    color=TEXT,
    bold=False,
    align="l",
    valign="top",
):
    return shape(
        idx,
        name,
        x,
        y,
        w,
        h,
        fill=BG,
        text=text,
        size=size,
        color=color,
        bold=bold,
        align=align,
        valign=valign,
        radius=False,
        margin=0,
    )


def circle(idx, name, x, y, d, fill, text="", size=18, color=BG, bold=True):
    paragraphs = tx(text, size=size, color=color, bold=bold, align="ctr") if text else ""
    text_xml = (
        f'<p:txBody><a:bodyPr anchor="ctr" lIns="0" rIns="0" tIns="0" bIns="0"/>'
        f'<a:lstStyle/>{paragraphs}</p:txBody>'
        if text
        else ""
    )
    return (
        f'<p:sp><p:nvSpPr><p:cNvPr id="{idx}" name="{escape(name)}"/>'
        f'<p:cNvSpPr txBox="{1 if text else 0}"/><p:nvPr/></p:nvSpPr>'
        f'<p:spPr><a:xfrm><a:off x="{emu(x)}" y="{emu(y)}"/>'
        f'<a:ext cx="{emu(d)}" cy="{emu(d)}"/></a:xfrm>'
        f'<a:prstGeom prst="ellipse"><a:avLst/></a:prstGeom>'
        f'<a:solidFill><a:srgbClr val="{fill}"/></a:solidFill>'
        f'<a:ln><a:noFill/></a:ln></p:spPr>{text_xml}</p:sp>'
    )


def line(idx, name, x1, y1, x2, y2, color=MINT, width=2):
    return (
        f'<p:cxnSp><p:nvCxnSpPr><p:cNvPr id="{idx}" name="{escape(name)}"/>'
        f'<p:cNvCxnSpPr/><p:nvPr/></p:nvCxnSpPr><p:spPr>'
        f'<a:xfrm><a:off x="{emu(x1)}" y="{emu(y1)}"/>'
        f'<a:ext cx="{emu(x2 - x1)}" cy="{emu(y2 - y1)}"/></a:xfrm>'
        f'<a:prstGeom prst="line"><a:avLst/></a:prstGeom>'
        f'<a:ln w="{width * 12700}"><a:solidFill><a:srgbClr val="{color}"/>'
        f'</a:solidFill><a:tailEnd type="none"/><a:headEnd type="triangle"/></a:ln>'
        f'</p:spPr></p:cxnSp>'
    )


def frame(title, section, number, body, accent=MINT):
    items = []
    items.append(shape(2, "Accent", 0, 0, 0.12, H, fill=accent, radius=False))
    items.append(text_box(3, "Section", 0.55, 0.36, 5.4, 0.3, section.upper(), 11, accent, True))
    items.append(text_box(4, "Titre", 0.55, 0.78, 12.0, 0.65, title, 30, WHITE, True))
    items.extend(body)
    items.append(text_box(90, "Marque", 0.55, 7.08, 3.0, 0.18, "ƉEƉE  |  SECURE IN FIRST", 8, MUTED, True))
    items.append(text_box(91, "Numéro", 12.25, 7.05, 0.5, 0.2, f"{number:02d}", 9, accent, True, "r"))
    return items


def slide_xml(items, bg=BG):
    body = "".join(items)
    return f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
 xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
 xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
 <p:cSld><p:bg><p:bgPr><a:solidFill><a:srgbClr val="{bg}"/></a:solidFill><a:effectLst/></p:bgPr></p:bg>
 <p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>
 <p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>
 <a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>
 {body}</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>
</p:sld>'''


slides = []

# 1 - Couverture
s = [
    shape(2, "Bloc accent", 8.85, -0.3, 4.9, 8.1, fill=MINT_DARK, radius=False),
    shape(3, "Ligne", 0.7, 0.65, 1.1, 0.08, fill=MINT, radius=False),
    text_box(4, "Marque", 0.7, 1.2, 7.4, 1.1, "ƉEƉE", 54, WHITE, True),
    text_box(5, "Titre", 0.7, 2.35, 7.4, 1.25, "L'audit cybersécurité\norchestré par des agents IA", 30, TEXT, True),
    text_box(6, "Sous-titre", 0.72, 4.15, 6.8, 0.65, "Voir, comprendre et corriger les risques numériques.", 18, MUTED),
    shape(7, "Badge", 0.72, 5.25, 3.55, 0.48, fill=SURFACE_2, line=MINT, text="CYBER INNOVATION CHALLENGE", size=10, color=MINT, bold=True, align="ctr"),
    circle(8, "Bouclier 1", 10.05, 1.15, 2.45, MINT, "Ɖ", 58, BG),
    text_box(9, "Signature", 9.35, 4.15, 3.55, 0.7, "SECURE\nIN FIRST", 20, WHITE, True, "ctr"),
    text_box(10, "Pitch", 9.35, 6.35, 3.55, 0.25, "PRÉSENTATION DU PROJET", 9, TEXT, True, "ctr"),
]
slides.append(slide_xml(s))

# 2 - Sommaire
topics = [
    "Contexte",
    "Problématique",
    "Notre solution",
    "Fonctionnement",
    "Cible",
    "Plus-value",
    "Démonstration",
    "Impact local",
    "Notre vision",
]
body = []
for i, topic in enumerate(topics):
    col, row = i % 3, i // 3
    x, y = 0.62 + col * 4.12, 1.75 + row * 1.55
    body.append(shape(10 + i, topic, x, y, 3.7, 1.05, fill=SURFACE, line=SURFACE_2))
    body.append(circle(30 + i, f"N{i + 1}", x + 0.22, y + 0.22, 0.58, MINT if i < 3 else BLUE, str(i + 1), 13, BG))
    body.append(text_box(50 + i, f"T{i + 1}", x + 0.98, y + 0.35, 2.45, 0.28, topic, 16, WHITE, True))
slides.append(slide_xml(frame("Sommaire", "Pitch", 2, body)))

# 3 - Contexte et problématique
body = [
    shape(10, "Citation", 0.62, 1.72, 5.0, 4.55, fill=SURFACE, line=SURFACE_2),
    text_box(11, "Accroche", 1.0, 2.1, 4.25, 1.2, "La surface numérique grandit.\nLes risques aussi.", 27, WHITE, True),
    text_box(12, "Explication", 1.0, 4.1, 4.0, 1.3, "Sites, API et services cloud évoluent vite, mais la surveillance reste souvent ponctuelle.", 17, MUTED),
]
problems = [
    ("01", "Visibilité limitée", "Les actifs exposés sont mal cartographiés."),
    ("02", "Expertise rare", "Les résultats techniques restent difficiles à exploiter."),
    ("03", "Réaction lente", "Les priorités de correction manquent de clarté."),
]
for i, (num, title, desc) in enumerate(problems):
    y = 1.72 + i * 1.55
    body += [
        circle(20 + i, num, 6.15, y + 0.14, 0.66, [PINK, AMBER, BLUE][i], num, 11, BG),
        text_box(30 + i, title, 7.0, y, 4.9, 0.38, title, 18, WHITE, True),
        text_box(40 + i, desc, 7.0, y + 0.48, 4.9, 0.52, desc, 14, MUTED),
    ]
slides.append(slide_xml(frame("Contexte & problématique", "Pourquoi", 3, body, PINK)))

# 4 - Solution
body = [
    circle(10, "Centre", 5.28, 2.35, 2.6, MINT, "ƉEƉE", 30, BG),
    text_box(11, "Promesse", 4.45, 5.18, 4.3, 0.55, "Un audit lisible, guidé et actionnable.", 18, WHITE, True, "ctr"),
]
pillars = [
    (0.65, 1.75, "01", "Cartographier", "Surface exposée"),
    (9.15, 1.75, "02", "Analyser", "Risques et configurations"),
    (0.65, 4.15, "03", "Expliquer", "Rapport priorisé"),
    (9.15, 4.15, "04", "Corriger", "Plan d'action concret"),
]
for i, (x, y, num, title, sub) in enumerate(pillars):
    body += [
        shape(20 + i, title, x, y, 3.55, 1.35, fill=SURFACE, line=MINT if i % 2 == 0 else BLUE),
        circle(30 + i, num, x + 0.22, y + 0.28, 0.58, MINT if i % 2 == 0 else BLUE, num, 11, BG),
        text_box(40 + i, title, x + 0.98, y + 0.23, 2.25, 0.35, title, 17, WHITE, True),
        text_box(50 + i, sub, x + 0.98, y + 0.72, 2.25, 0.28, sub, 12, MUTED),
    ]
slides.append(slide_xml(frame("Notre solution", "Réponse", 4, body)))

# 5 - Fonctionnement
steps = [
    ("1", "Cible", "Domaine"),
    ("2", "Preuve", "Propriété"),
    ("3", "Agents", "Orchestration"),
    ("4", "Analyse", "Priorisation"),
    ("5", "Rapport", "Corrections"),
]
body = [text_box(10, "Intro", 0.62, 1.58, 11.8, 0.4, "Un parcours sécurisé en cinq étapes.", 18, MUTED)]
for i, (num, title, sub) in enumerate(steps):
    x = 0.62 + i * 2.47
    if i < 4:
        body.append(line(20 + i, f"Lien {i}", x + 1.5, 3.18, x + 2.34, 3.18, MINT, 2))
    body += [
        circle(30 + i, f"Étape {num}", x + 0.62, 2.35, 1.15, MINT if i in (0, 4) else BLUE, num, 22, BG),
        text_box(40 + i, title, x, 3.78, 2.25, 0.35, title, 17, WHITE, True, "ctr"),
        text_box(50 + i, sub, x, 4.28, 2.25, 0.3, sub, 12, MUTED, False, "ctr"),
    ]
body.append(shape(70, "Sécurité", 3.35, 5.35, 6.6, 0.62, fill=SURFACE_2, line=MINT, text="Aucun audit sans autorisation de propriété", size=14, color=MINT, bold=True, align="ctr"))
slides.append(slide_xml(frame("Fonctionnement", "Parcours", 5, body, BLUE)))

# 6 - Cible
targets = [
    ("PME & startups", "Sécuriser sans équipe cyber dédiée.", MINT, "P"),
    ("Institutions", "Suivre les actifs et prioriser les actions.", BLUE, "I"),
    ("Équipes techniques", "Accélérer l'analyse et la remédiation.", AMBER, "T"),
]
body = []
for i, (title, desc, color, letter) in enumerate(targets):
    x = 0.62 + i * 4.12
    body += [
        shape(10 + i, title, x, 1.9, 3.72, 3.85, fill=SURFACE, line=color),
        circle(20 + i, letter, x + 1.36, 2.35, 1.0, color, letter, 25, BG),
        text_box(30 + i, title, x + 0.35, 3.65, 3.0, 0.55, title, 20, WHITE, True, "ctr"),
        text_box(40 + i, desc, x + 0.45, 4.55, 2.8, 0.75, desc, 14, MUTED, False, "ctr"),
    ]
slides.append(slide_xml(frame("Cible", "Utilisateurs", 6, body)))

# 7 - Plus-value
values = [
    ("Clarté", "Du signal technique à la décision.", MINT),
    ("Rapidité", "Un parcours automatisé et guidé.", BLUE),
    ("Priorisation", "Les risques critiques d'abord.", PINK),
    ("Traçabilité", "Historique, score et progression.", AMBER),
]
body = []
for i, (title, desc, color) in enumerate(values):
    col, row = i % 2, i // 2
    x, y = 0.62 + col * 6.18, 1.72 + row * 2.12
    body += [
        shape(10 + i, title, x, y, 5.75, 1.65, fill=SURFACE, line=color),
        shape(20 + i, "Bande", x, y, 0.12, 1.65, fill=color, radius=False),
        text_box(30 + i, title, x + 0.42, y + 0.3, 2.25, 0.38, title, 19, WHITE, True),
        text_box(40 + i, desc, x + 0.42, y + 0.88, 4.75, 0.4, desc, 14, MUTED),
    ]
slides.append(slide_xml(frame("Plus-value", "Différenciation", 7, body, AMBER)))

# 8 - Démonstration
demo = [
    ("01", "Connexion", "Accès sécurisé"),
    ("02", "Plateforme", "Ajout du domaine"),
    ("03", "Vérification", "Preuve de propriété"),
    ("04", "Audit", "Agents en direct"),
    ("05", "Rapport", "Score et plan d'action"),
]
body = [
    shape(10, "Live", 9.9, 1.36, 2.35, 0.5, fill=PINK, text="DÉMO EN DIRECT", size=11, color=WHITE, bold=True, align="ctr"),
]
for i, (num, title, desc) in enumerate(demo):
    y = 1.78 + i * 0.92
    body += [
        circle(20 + i, num, 0.68, y, 0.56, MINT if i < 4 else BLUE, num, 10, BG),
        text_box(30 + i, title, 1.48, y, 3.0, 0.28, title, 16, WHITE, True),
        text_box(40 + i, desc, 4.15, y + 0.02, 3.5, 0.25, desc, 13, MUTED),
    ]
body += [
    shape(60, "Écran", 8.35, 2.12, 4.35, 3.45, fill=SURFACE, line=MINT),
    shape(61, "Top", 8.35, 2.12, 4.35, 0.38, fill=SURFACE_2, radius=False),
    circle(62, "Dot1", 8.55, 2.24, 0.12, PINK),
    circle(63, "Dot2", 8.77, 2.24, 0.12, AMBER),
    circle(64, "Dot3", 8.99, 2.24, 0.12, MINT),
    text_box(65, "Écran titre", 8.72, 2.85, 3.55, 0.35, "ORCHESTRATION", 14, MINT, True, "ctr"),
    circle(66, "Agent1", 8.95, 3.62, 0.7, BLUE, "A1", 10, BG),
    circle(67, "Agent2", 10.18, 4.12, 0.7, MINT, "A2", 10, BG),
    circle(68, "Agent3", 11.4, 3.62, 0.7, AMBER, "A3", 10, BG),
    line(69, "A1 A2", 9.64, 3.97, 10.18, 4.4, MUTED, 1),
    line(70, "A2 A3", 10.88, 4.4, 11.4, 3.97, MUTED, 1),
]
slides.append(slide_xml(frame("Démonstration", "Produit", 8, body, PINK)))

# 9 - Impact local
impacts = [
    ("Compétences", "Diffuser les bonnes pratiques cyber."),
    ("Accessibilité", "Rendre l'audit compréhensible aux PME."),
    ("Prévention", "Corriger avant qu'un incident ne survienne."),
    ("Écosystème", "Valoriser l'innovation technologique locale."),
]
body = [
    text_box(10, "Accroche", 0.62, 1.55, 11.7, 0.65, "Renforcer la résilience numérique, au plus près des organisations.", 21, WHITE, True, "ctr"),
]
for i, (title, desc) in enumerate(impacts):
    x = 0.62 + i * 3.08
    body += [
        circle(20 + i, title, x + 0.88, 2.65, 1.15, MINT if i % 2 == 0 else BLUE, str(i + 1), 20, BG),
        text_box(30 + i, title, x, 4.1, 2.9, 0.38, title, 17, WHITE, True, "ctr"),
        text_box(40 + i, desc, x + 0.15, 4.72, 2.6, 0.8, desc, 13, MUTED, False, "ctr"),
    ]
slides.append(slide_xml(frame("Impact local", "Retombées", 9, body)))

# 10 - Vision
roadmap = [
    ("Aujourd'hui", "Audit guidé\net rapport actionnable", MINT),
    ("Prochaine étape", "Surveillance continue\net collaboration", BLUE),
    ("Demain", "Référentiel cyber local\net défense proactive", AMBER),
]
body = []
for i, (period, goal, color) in enumerate(roadmap):
    x = 0.72 + i * 4.15
    body += [
        shape(10 + i, period, x, 2.05, 3.65, 3.2, fill=SURFACE, line=color),
        text_box(20 + i, period, x + 0.35, 2.45, 2.95, 0.42, period, 15, color, True, "ctr"),
        shape(30 + i, "Séparation", x + 1.32, 3.15, 1.0, 0.06, fill=color, radius=False),
        text_box(40 + i, goal, x + 0.35, 3.62, 2.95, 0.9, goal, 17, WHITE, True, "ctr"),
    ]
    if i < 2:
        body.append(line(50 + i, "Suite", x + 3.72, 3.65, x + 4.05, 3.65, MUTED, 2))
slides.append(slide_xml(frame("Notre vision", "Ambition", 10, body, BLUE)))

# 11 - Conclusion
body = [
    shape(10, "Grand cadre", 0.72, 1.58, 11.88, 4.65, fill=SURFACE, line=MINT),
    text_box(11, "Phrase", 1.45, 2.25, 10.4, 1.25, "La cybersécurité devient\nvisible, compréhensible et actionnable.", 30, WHITE, True, "ctr"),
    shape(12, "Séparation", 5.5, 3.92, 2.3, 0.07, fill=MINT, radius=False),
    text_box(13, "Synthèse", 2.1, 4.45, 9.2, 0.5, "ƉEƉE transforme l'audit en parcours de décision.", 18, MUTED, False, "ctr"),
    shape(14, "CTA", 4.52, 5.35, 4.3, 0.58, fill=MINT, text="SÉCURISONS L'AVENIR NUMÉRIQUE", size=12, color=BG, bold=True, align="ctr"),
]
slides.append(slide_xml(frame("Conclusion", "Message final", 11, body)))


content_types = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
 <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
 <Default Extension="xml" ContentType="application/xml"/>
 <Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>
 <Override PartName="/ppt/slideMasters/slideMaster1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideMaster+xml"/>
 <Override PartName="/ppt/slideLayouts/slideLayout1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slideLayout+xml"/>
 <Override PartName="/ppt/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>
 <Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>
 <Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>
''' + "".join(
    f' <Override PartName="/ppt/slides/slide{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>\n'
    for i in range(1, len(slides) + 1)
) + "</Types>"

root_rels = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>
 <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>
 <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>
</Relationships>'''

presentation = f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
 xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
 xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
 <p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst>
 <p:sldIdLst>{''.join(f'<p:sldId id="{255+i}" r:id="rId{i+1}"/>' for i in range(1, len(slides)+1))}</p:sldIdLst>
 <p:sldSz cx="{emu(W)}" cy="{emu(H)}" type="screen16x9"/>
 <p:notesSz cx="6858000" cy="9144000"/>
</p:presentation>'''

presentation_rels = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="slideMasters/slideMaster1.xml"/>
''' + "".join(
    f' <Relationship Id="rId{i+1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide{i}.xml"/>\n'
    for i in range(1, len(slides) + 1)
) + "</Relationships>"

slide_master = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldMaster xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
 xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
 xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">
 <p:cSld name=""><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/>
 <p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/>
 <a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm>
 </p:grpSpPr></p:spTree></p:cSld>
 <p:sldLayoutIdLst><p:sldLayoutId id="1" r:id="rId1"/></p:sldLayoutIdLst>
 <p:txStyles><p:titleStyle/><p:bodyStyle/><p:otherStyle/></p:txStyles>
</p:sldMaster>'''

slide_master_rels = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>
 <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme" Target="../theme/theme1.xml"/>
</Relationships>'''

slide_layout = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<p:sldLayout xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"
 xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
 xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" type="blank">
 <p:cSld name="Vide"><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/>
 <p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/>
 <a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm>
 </p:grpSpPr></p:spTree></p:cSld>
 <p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr>
</p:sldLayout>'''

slide_layout_rels = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideMaster" Target="../slideMasters/slideMaster1.xml"/>
</Relationships>'''

theme = f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="DEDE">
 <a:themeElements><a:clrScheme name="DEDE">
  <a:dk1><a:srgbClr val="{BG}"/></a:dk1><a:lt1><a:srgbClr val="{WHITE}"/></a:lt1>
  <a:dk2><a:srgbClr val="{SURFACE}"/></a:dk2><a:lt2><a:srgbClr val="{TEXT}"/></a:lt2>
  <a:accent1><a:srgbClr val="{MINT}"/></a:accent1><a:accent2><a:srgbClr val="{BLUE}"/></a:accent2>
  <a:accent3><a:srgbClr val="{PINK}"/></a:accent3><a:accent4><a:srgbClr val="{AMBER}"/></a:accent4>
  <a:accent5><a:srgbClr val="{MINT_DARK}"/></a:accent5><a:accent6><a:srgbClr val="{MUTED}"/></a:accent6>
  <a:hlink><a:srgbClr val="{BLUE}"/></a:hlink><a:folHlink><a:srgbClr val="{MINT}"/></a:folHlink>
 </a:clrScheme><a:fontScheme name="Aptos"><a:majorFont><a:latin typeface="Aptos Display"/>
 <a:ea typeface=""/><a:cs typeface=""/></a:majorFont><a:minorFont><a:latin typeface="Aptos"/>
 <a:ea typeface=""/><a:cs typeface=""/></a:minorFont></a:fontScheme>
 <a:fmtScheme name="DEDE"><a:fillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:fillStyleLst>
 <a:lnStyleLst><a:ln w="9525"><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:ln></a:lnStyleLst>
 <a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst>
 <a:bgFillStyleLst><a:solidFill><a:schemeClr val="phClr"/></a:solidFill></a:bgFillStyleLst>
 </a:fmtScheme></a:themeElements></a:theme>'''

core = '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
 xmlns:dc="http://purl.org/dc/elements/1.1/"
 xmlns:dcterms="http://purl.org/dc/terms/"
 xmlns:dcmitype="http://purl.org/dc/dcmitype/"
 xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
 <dc:title>ƉEƉE - Présentation du projet</dc:title>
 <dc:subject>Pitch de la plateforme d'audit cybersécurité</dc:subject>
 <dc:creator>TresorAlad</dc:creator>
 <cp:keywords>cybersécurité, audit, agents IA, DEDE</cp:keywords>
 <dc:description>Présentation concise du contexte, de la solution et de l'impact.</dc:description>
</cp:coreProperties>'''

app = f'''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"
 xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">
 <Application>Microsoft Office PowerPoint</Application><PresentationFormat>Écran 16:9</PresentationFormat>
 <Slides>{len(slides)}</Slides><Notes>0</Notes><HiddenSlides>0</HiddenSlides>
</Properties>'''

with zipfile.ZipFile(OUTPUT, "w", zipfile.ZIP_DEFLATED) as z:
    z.writestr("[Content_Types].xml", content_types)
    z.writestr("_rels/.rels", root_rels)
    z.writestr("docProps/core.xml", core)
    z.writestr("docProps/app.xml", app)
    z.writestr("ppt/presentation.xml", presentation)
    z.writestr("ppt/_rels/presentation.xml.rels", presentation_rels)
    z.writestr("ppt/slideMasters/slideMaster1.xml", slide_master)
    z.writestr("ppt/slideMasters/_rels/slideMaster1.xml.rels", slide_master_rels)
    z.writestr("ppt/slideLayouts/slideLayout1.xml", slide_layout)
    z.writestr("ppt/slideLayouts/_rels/slideLayout1.xml.rels", slide_layout_rels)
    z.writestr("ppt/theme/theme1.xml", theme)
    for i, slide in enumerate(slides, 1):
        z.writestr(f"ppt/slides/slide{i}.xml", slide)
        z.writestr(
            f"ppt/slides/_rels/slide{i}.xml.rels",
            '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
 <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slideLayout" Target="../slideLayouts/slideLayout1.xml"/>
</Relationships>''',
        )

print(f"Présentation générée : {OUTPUT}")
print(f"Nombre de diapositives : {len(slides)}")
