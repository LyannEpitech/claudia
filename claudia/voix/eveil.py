# Declenchement au mot "Claudia". Tout reste local ; une phrase sans le mot est oubliee aussitot, sans trace.
import re,time,collections,difflib,unicodedata,numpy as np
N=800  # trames de 50 ms a 16 kHz
def son(t):
    "Ecriture phonetique grossiere : Claudia, Clodiat, Klaudya donnent tous klodia."
    t=unicodedata.normalize('NFD',t.lower()).encode('ascii','ignore').decode(); t=re.sub('[^a-z]','',t)
    for a,b in (('eau','o'),('au','o'),('aw','o'),('ou','o'),('ph','f'),('ch','k'),('qu','k'),('y','i'),('dj','d'),('dg','d'),('h','')): t=t.replace(a,b)
    t=re.sub('c(?=[ei])','s',t).replace('c','k').replace('q','k'); t=re.sub(r'(.)\1+',r'\1',t)
    return re.sub('[tse]+$','',t) or t
PIEGES={'cloudy','cloudier','clouds','clouded','colada','claudio'}  # mots anglais trop proches du mot d'appel
def proche(m):
    if m.lower() in PIEGES: return False
    k=son(m); return k in ('oktodia','dikloda','kloda') or 5<=len(k)<=8 and difflib.SequenceMatcher(None,k,'klodia').ratio()>=.8
def reveil(t):
    "Texte qui suit le mot d'appel, cherche dans les trois premiers mots ; None s'il n'y est pas."
    W=list(re.finditer(r"[^\W\d_]+",t))
    for d in range(min(3,len(W))):
        for n in (3,2,1):
            if d+n<=len(W) and all(len(x.group())<=5 for x in W[d:d+n] if n>1) and proche(''.join(x.group() for x in W[d:d+n])):
                return t[W[d+n-1].end():].strip(' ,.!?;:-')
    for x in W[3:]:  # appel apres une autre phrase, sans vraie pause : le mot exact, en debut de phrase
        if son(x.group())=='klodia' and re.search(r'[.!?\u2026]\W*$',t[:x.start()]): return t[x.end():].strip(' ,.!?;:-')
class Decoupe:
    "Coupe le son en phrases : renvoie la phrase quand un silence suit."
    def __init__(s): s.raz(); s.fond=.002; s.dites=0  # dites : trames de voix de la derniere phrase
    def raz(s): s.avant=collections.deque(maxlen=8); s.p=[]; s.voix=0; s.muet=0
    def ajoute(s,x):
        r=float(np.sqrt(np.mean(x*x))); parle=r>max(.006,3*s.fond)
        if not s.p:
            if not parle: s.fond=.98*s.fond+.02*min(r,.01)
            s.avant.append((x,parle))
            if sum(v for _,v in list(s.avant)[-4:])>=2: s.p=[y for y,_ in s.avant]; s.voix=2; s.muet=0
            return None
        s.p.append(x); s.voix+=parle; s.muet=0 if parle else s.muet+1
        if s.muet>=18 or len(s.p)>=500:
            a=np.concatenate(s.p); ok=s.voix>=6; s.dites=s.voix; s.raz(); return a if ok else None
class Eveil:
    def __init__(s,transcrire): s.t=transcrire; s.attend=0
    def phrase(s,a,maintenant=None,texte=None):
        "-> ('question',texte), ('appel','') si le mot seul, ou None. texte : transcription deja faite."
        now=maintenant or time.time(); g=min(20,.8/max(float(np.abs(a).max()),1e-4))
        if now<s.attend: s.attend=0; r=s.t(a*g) if texte is None else texte; return ('question',reveil(r) or r) if r else None
        r=s.t(a*g) if texte is None else texte; q=reveil(r)
        if q is None: return None
        if len(q)<3: s.attend=now+9; return ('appel','')
        return ('question',q)
