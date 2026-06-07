"""2026 World Cup teams, groups, confederations, and host list."""

# Italian display name -> (canonical English name, group, confederation)
TEAMS_INFO = {
    "Messico": ("Mexico", "A", "CONCACAF"),
    "Sudafrica": ("South Africa", "A", "CAF"),
    "Corea del Sud": ("South Korea", "A", "AFC"),
    "Repubblica Ceca": ("Czech Republic", "A", "UEFA"),
    "Canada": ("Canada", "B", "CONCACAF"),
    "Svizzera": ("Switzerland", "B", "UEFA"),
    "Qatar": ("Qatar", "B", "AFC"),
    "Bosnia ed Erzegovina": ("Bosnia and Herzegovina", "B", "UEFA"),
    "Brasile": ("Brazil", "C", "CONMEBOL"),
    "Marocco": ("Morocco", "C", "CAF"),
    "Haiti": ("Haiti", "C", "CONCACAF"),
    "Scozia": ("Scotland", "C", "UEFA"),
    "Stati Uniti": ("United States", "D", "CONCACAF"),
    "Paraguay": ("Paraguay", "D", "CONMEBOL"),
    "Australia": ("Australia", "D", "AFC"),
    "Turchia": ("Turkey", "D", "UEFA"),
    "Germania": ("Germany", "E", "UEFA"),
    "Curaçao": ("Curacao", "E", "CONCACAF"),
    "Costa d'Avorio": ("Ivory Coast", "E", "CAF"),
    "Ecuador": ("Ecuador", "E", "CONMEBOL"),
    "Paesi Bassi": ("Netherlands", "F", "UEFA"),
    "Giappone": ("Japan", "F", "AFC"),
    "Tunisia": ("Tunisia", "F", "CAF"),
    "Svezia": ("Sweden", "F", "UEFA"),
    "Belgio": ("Belgium", "G", "UEFA"),
    "Egitto": ("Egypt", "G", "CAF"),
    "Iran": ("Iran", "G", "AFC"),
    "Nuova Zelanda": ("New Zealand", "G", "OFC"),
    "Spagna": ("Spain", "H", "UEFA"),
    "Capo Verde": ("Cape Verde", "H", "CAF"),
    "Arabia Saudita": ("Saudi Arabia", "H", "AFC"),
    "Uruguay": ("Uruguay", "H", "CONMEBOL"),
    "Francia": ("France", "I", "UEFA"),
    "Senegal": ("Senegal", "I", "CAF"),
    "Norvegia": ("Norway", "I", "UEFA"),
    "Iraq": ("Iraq", "I", "AFC"),
    "Argentina": ("Argentina", "J", "CONMEBOL"),
    "Algeria": ("Algeria", "J", "CAF"),
    "Austria": ("Austria", "J", "UEFA"),
    "Giordania": ("Jordan", "J", "AFC"),
    "Portogallo": ("Portugal", "K", "UEFA"),
    "Colombia": ("Colombia", "K", "CONMEBOL"),
    "Uzbekistan": ("Uzbekistan", "K", "AFC"),
    "RD del Congo": ("DR Congo", "K", "CAF"),
    "Inghilterra": ("England", "L", "UEFA"),
    "Croazia": ("Croatia", "L", "UEFA"),
    "Panama": ("Panama", "L", "CONCACAF"),
    "Ghana": ("Ghana", "L", "CAF"),
}

# Host nations: their group-stage matches are played at home, not on neutral ground.
HOSTS_EN = {"United States", "Mexico", "Canada"}

# English canonical name -> Italian display name
EN_TO_IT = {en: it for it, (en, _, _) in TEAMS_INFO.items()}


def english_names() -> set[str]:
    return {en for (en, _, _) in TEAMS_INFO.values()}
