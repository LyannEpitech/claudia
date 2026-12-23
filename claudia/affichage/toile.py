"""Dessin net par-dessus les autres fenetres : texte et formes lisses, vraie transparence.

Toile = une image ou l'on dessine. Fenetre = une fenetre sans bord, traversee par les clics, qui ne prend jamais le clavier.
Windows : GDI+ et fenetres superposees. Linux : cairo, Pango et X11. Rien a installer dans les deux cas."""
from claudia import systeme

if systeme.WINDOWS:
    from claudia.affichage.toile_windows import Fenetre, Toile, messages, police, prepare  # noqa: F401
else:
    from claudia.affichage.toile_linux import Fenetre, Toile, messages, police, prepare  # noqa: F401
