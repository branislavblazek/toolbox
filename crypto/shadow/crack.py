#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Prelomenie hesiel zo suboru 'login:salt:hash' (hash = base64(MD5(heslo+salt))).

Rozdelenie prace:
  * MENA a ZDROBNENINY (max 1 velke pismeno)  -> Python (tento skript)
  * vsetko ostatne (brute-force)              -> hashcat

Struktura priecinkov:
  data/        vstupne shadow subory (shadow1.txt, ...) a volitelne mena.txt
  vysledky/    vystupy (vytvori sa automaticky)

POUZITIE (priklad pre shadow1) - staci tento jeden skript + hashcat:

  1) python3 crack.py shadow1
        prelomi mena, zapise vysledky + subor pre hashcat a vypise hashcat prikazy

  2) hashcat (prikazy vypise krok 1), vystup uloz do vysledky/shadow1_show.txt

  3) python3 crack.py shadow1 --merge
        spoji mena (Python) + brute (hashcat) do vysledky/shadow1_vysledky.txt
"""

import base64
import os
import sys
from hashlib import md5

BASE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE, "data")
OUT_DIR = os.path.join(BASE, "vysledky")

# Zabudovany zoznam slovenskych krstnych mien a beznych zdrobnenin (ASCII,
# male pismena). Ak existuje data/mena.txt, jeho obsah sa pridá.
MENA = """
adam adrian alan albert albin alexander alexej alfonz alfred alojz ambroz
andrej anton arnold arpad aurel bartolomej benjamin bernard blazej bohdan
bohumil bohus bohuslav boris branislav bruno ctibor cyril dalibor daniel
david denis dezider dionyz dominik drahoslav dusan edmund eduard emanuel
emil erik ervin eugen fedor ferdinand filip florian frantisek fridrich
gabriel gejza gregor gustav hubert hugo igor ignac imrich ivan izidor jakub
jan jaromir jaroslav jozef julius juraj kamil karol kazimir klement kornel
kristian ladislav leonard leopold lubomir lubos ludovit lukas marcel marek
marian martin matej matus maximilian medard metod michal mikulas milan
miloslav miroslav mojmir norbert oldrich oliver ondrej oskar oto pavol
patrik peter radoslav radovan rastislav richard robert roland roman rudolf
samuel sebastian servac severin silvester simon stanislav stefan svatopluk
svetozar teodor timotej tibor tomas urban valentin vavrinec viktor viliam
vincent vit vladimir vojtech zdeno zigmund zoltan
adela agata alena alexandra alica alzbeta andrea anna antonia barbora beata
bibiana blazena bohdana bozena brigita cecilia dagmar dana daniela dasa
denisa diana dominika dorota drahomira edita elena eliska ema emilia erika
estera eva filomena frantiska gabriela gizela hana helena henrieta hermina
hilda ida irena ivana iveta jana jarmila jaroslava jozefina judita julia
juliana justina kamila karina karolina katarina klara klaudia kornelia
kristina kvetoslava laura lea lenka libusa linda livia ludmila lubica lucia
lujza lydia magdalena maria marcela margareta marianna marta martina matilda
michaela milada milena miroslava miriam monika nada natalia nela nikola nina
nora olga olympia otilia patricia paula paulina petra petronela radka regina
renata rozalia ruzena sabina sara sidonia silvia simona slavomira sofia
stanislava stela svetlana tamara tatiana teodora tereza timea ulrika ursula
valentina valeria vanda veronika viera viktoria vilma viola vlasta xenia
zdenka zina zita zlatica zofia zora zuzana
janko jurko peto palo pavko tono tonko dodo jozko ferko misko maros zuzka
zuzi katka kaja janka hanka evka majka marika lucka luci terka danka dano
vierka natalka barca baska sasa sarka simi timka verca martinko majo majko
danko denko filko tomko tomi samko samo kubo kubko michalko milanko robo
robko radko ivanka ivko julka julo karolko kajo stevo stevko vilko vinco
betka elka emka ninka saska zofka hanca anka ela ema nelka petko
palko janicko marcelko lacko laco vladko vlado mirko miro miso misko fero
jano juro
adka alenka anicka bela betka bibka borko brano dadka dejo denka domco domi
edko elenka erka evicka fifo gabika gabo hela helenka idka igi ivka jajka
jarka jarko jaro jela jojo julka kajka kamilka kata kika klarka klaudika
kornelka kristinka lali leni lili livka lubka lubko ludka lydka maca macka
madka magda mara marienka marka mato maxo mia mija mika milka mimi mino mirka
miska mojo monca monka nadka niki noro olinka ondro otko paulinka pepo peta
pista poldo rado rasto renka riso rudo ruzenka sabi sima simka sofka stano
stefko sveto tanka tina ulka vali vandka vaso vera verka vitko vojto zitka
zoli
""".split()

NEPRELOMENE = "<NEPRELOMENE>"


def cesty(name):
    """Z 'shadow1' (alebo cesty k suboru) odvodi vsetky potrebne cesty."""
    if os.path.sep in name or name.endswith(".txt"):
        vstup = os.path.abspath(name)
        stem = os.path.splitext(os.path.basename(name))[0]
    else:
        stem = name
        vstup = os.path.join(DATA_DIR, stem + ".txt")
    return {
        "stem": stem,
        "vstup": vstup,
        "hashcat": os.path.join(OUT_DIR, stem + "_hashcat.txt"),
        "show": os.path.join(OUT_DIR, stem + "_show.txt"),
        "vysledky": os.path.join(OUT_DIR, stem + "_vysledky.txt"),
    }


def nacitaj(path):
    """Vrati zoznam dictov: {login, salt, hash_hex}."""
    zazn = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            login, salt, h = line.split(":")
            zazn.append({
                "login": login,
                "salt": salt,
                "hash_hex": base64.b64decode(h).hex(),
            })
    return zazn


def varianty(slovo):
    """Slovo male + kazda verzia s prave jednym velkym pismenom."""
    yield slovo
    for i in range(len(slovo)):
        yield slovo[:i] + slovo[i].upper() + slovo[i + 1:]


def zoznam_mien():
    base = set(MENA)
    extra = os.path.join(DATA_DIR, "mena.txt")
    if os.path.exists(extra):
        with open(extra, "r", encoding="utf-8") as f:
            for w in f.read().split():
                base.add(w.strip().lower())
    return sorted(base)


def crack_mena(zazn):
    """Vrati dict login -> heslo pre heslá, ktore su meno/zdrobnenina."""
    solved = {}
    aktiv = list(zazn)
    for meno in zoznam_mien():
        for cand in varianty(meno):
            cb = cand.encode()
            found = None
            for z in aktiv:
                if md5(cb + z["salt"].encode()).hexdigest() == z["hash_hex"]:
                    solved[z["login"]] = cand
                    print(f"   ✓ {z['login']:<14} = {cand}")
                    found = z
                    break
            if found:
                aktiv.remove(found)
                if not aktiv:
                    return solved
    return solved


def rel(path):
    return os.path.relpath(path, BASE)


def rezim_crack(name):
    c = cesty(name)
    zazn = nacitaj(c["vstup"])
    os.makedirs(OUT_DIR, exist_ok=True)
    print(f"Subor {rel(c['vstup'])}: {len(zazn)} hesiel\n")
    print("== Mena a zdrobneniny (Python) ==")
    solved = crack_mena(zazn)
    print(f"   -> mena prelomili {len(solved)}/{len(zazn)}\n")

    with open(c["vysledky"], "w", encoding="utf-8") as f:
        for z in zazn:
            f.write(f"{z['login']}:{solved.get(z['login'], NEPRELOMENE)}\n")

    rem = [z for z in zazn if z["login"] not in solved]
    with open(c["hashcat"], "w", encoding="utf-8") as f:
        for z in rem:
            f.write(f"{z['hash_hex']}:{z['salt']}\n")

    print("Zapisane:")
    print(f"   {rel(c['vysledky'])}   (zatial {len(solved)}/{len(zazn)})")
    print(f"   {rel(c['hashcat'])}   ({len(rem)} hashov pre hashcat)")
    if rem:
        hc = rel(c["hashcat"])
        print("\nTeraz spusti hashcat (mod 10 = md5($pass.$salt)), masky v uvodzovkach:")
        print(f"  hashcat -m 10 -a 3 -O -1 '?l?u?d' {hc} "
              f"--increment --increment-min 4 --increment-max 5 '?1?1?1?1?1'")
        print(f"  hashcat -m 10 -a 3 -O {hc} "
              f"--increment --increment-min 6 --increment-max 7 '?l?l?l?l?l?l?l'")
        print(f"  hashcat -m 10 {hc} --show > {rel(c['show'])}")
        print(f"  python3 crack.py {c['stem']} --merge")


def rezim_merge(name):
    c = cesty(name)
    zazn = nacitaj(c["vstup"])

    # uz prelomene mena z predchadzajuceho kroku
    heslo = {}
    if os.path.exists(c["vysledky"]):
        with open(c["vysledky"], "r", encoding="utf-8") as f:
            for line in f:
                if ":" not in line:
                    continue
                lg, pw = line.rstrip("\n").split(":", 1)
                if pw and pw != NEPRELOMENE:
                    heslo[lg] = pw

    # hashcat --show: 'hex:salt:heslo'
    hs = {}
    if os.path.exists(c["show"]):
        with open(c["show"], "r", encoding="utf-8") as f:
            for line in f:
                p = line.rstrip("\n").split(":")
                if len(p) >= 3:
                    hs[(p[0], p[1])] = ":".join(p[2:])
    else:
        print(f"POZOR: {rel(c['show'])} neexistuje - spustil si hashcat --show?")

    for z in zazn:
        if z["login"] not in heslo and (z["hash_hex"], z["salt"]) in hs:
            heslo[z["login"]] = hs[(z["hash_hex"], z["salt"])]

    crack = 0
    with open(c["vysledky"], "w", encoding="utf-8") as f:
        for z in zazn:
            pw = heslo.get(z["login"], NEPRELOMENE)
            if pw != NEPRELOMENE:
                crack += 1
            f.write(f"{z['login']}:{pw}\n")
    print(f"Spolu prelomenych {crack}/{len(zazn)} -> {rel(c['vysledky'])}")
    nepr = [z["login"] for z in zazn if z["login"] not in heslo]
    if nepr:
        print(f"Neprelomene ({len(nepr)}): {', '.join(nepr)}")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    if not args:
        print("Pouzitie: python3 crack.py <shadow1|cesta> [--merge]")
        return
    if "--merge" in sys.argv:
        rezim_merge(args[0])
    else:
        rezim_crack(args[0])


if __name__ == "__main__":
    main()
