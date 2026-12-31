"""First-name equivalence (nicknames) for matching counselor names to leaders. Stdlib only."""
_G="""william bill will billy willy liam wil
robert bob rob robby bobby bert robbie
peter pete
james jim jimmy jamie
edward ed ted eddie ned teddy
matthew matt matty
michael mike mikey mick mickey
thomas tom tommy thom
richard rick dick rich richie ricky
john jack johnny jon
jonathan jon jonny
joseph joe joey
charles charlie chuck chas chaz
christopher chris kit topher
christian chris
christine chris chrissy tina christina kristin kristen
daniel dan danny
david dave davey
anthony tony
andrew andy drew
alexander alex al xander sandy
alexandra alex alexa sandra sandy lexi
albert al bert
alan al allan allen
alfred al fred freddie
frederick fred freddie fritz rick
francis frank fran
franklin frank
gerald gerry jerry
gregory greg
henry hank harry hal
harold hal harry
jacob jake
joshua josh
kenneth ken kenny
lawrence larry laurie
leonard leo len lenny
louis lou louie
nicholas nick nicky nico
patrick pat patty paddy
patricia pat patty trish tricia
raymond ray
ronald ron ronnie
samuel sam sammy
samantha sam sammy
stephen steve steven stevie
steven steve stephen
timothy tim timmy
vincent vince vinny
walter walt wally
benjamin ben benny benji
bradley brad
gary gar
nathan nate nat
nathaniel nate nat nathan
zachary zach zack
douglas doug
donald don donnie
eugene gene
gordon gordy
herbert herb bert
howard howie
jerome jerry
joel joe
kevin kev
lewis lou lew
mitchell mitch
philip phil
phillip phil
randall randy
randolph randy
russell russ rusty
terrence terry
theodore ted teddy theo
victor vic
wesley wes
dwayne duane
elizabeth liz beth betty lizzie eliza betsy libby
katherine kate kathy katie kat cathy kathryn catherine
margaret maggie meg peggy marge margie
jennifer jen jenny jenn
Unit Member jess jessie
rebecca becky becca
susan sue susie suzanne
deborah deb debbie debra
barbara barb barbie
cynthia cindy
kimberly kim
melissa missy mel
pamela pam
sandra sandy
victoria vicky tori
abigail abby gail
amanda mandy
angela angie
dorothy dot dottie
judith judy
kathleen kathy kate
nancy nan
theresa terry tess tessa teresa
valerie val
""" 
NICK={}
for ln in _G.splitlines():
    ws=ln.split(); 
    for w in ws: NICK.setdefault(w,set()).add(ws[0])
def first_keys(w):
    """Canonical keys for a first name: itself plus every formal name it can be a nickname of."""
    w=(w or "").lower().strip(".")
    return {w}|NICK.get(w,set())
FORMAL={ln.split()[0] for ln in _G.splitlines() if ln.split()}
def canon_first(w):
    """Stable canonical first name: formal names map to themselves, nicknames to their (alphabetically first) formal name."""
    w=(w or "").lower().strip(".")
    if w in FORMAL or w not in NICK: return w
    return sorted(NICK[w])[0]
