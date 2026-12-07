// Words for the About card and the Field guide (EN/FR). No statistic is written here: every count
// shown next to these words is computed from the bundle in FieldGuide.tsx / AboutCard.tsx.
// Guidance under "On the ground" and "Questions to ask" is editorial, not data, and is labelled so.

import type { Lang } from "./types";

type T = Record<Lang, string>;

export const ABOUT = {
  title: { en: "About this atlas", fr: "À propos de cet atlas" } as T,
  lead: {
    en: "Canada funds world-class research and trains top talent, yet struggles to turn discoveries into homegrown companies and well-paid jobs. This free atlas shows, city by city, where that chain holds and where it breaks.",
    fr: "Le Canada finance une recherche de calibre mondial et forme des talents de premier plan, mais peine à transformer ses découvertes en entreprises d'ici et en emplois bien payés. Cet atlas gratuit montre, ville par ville, où cette chaîne tient et où elle se brise.",
  } as T,
  stagesLabel: { en: "Four stages from idea to company", fr: "Quatre étapes, de l'idée à l'entreprise" } as T,
  // Shown in full under the lead: the four stages (with the flow diagram after it), then the rest.
  stages: {
    en: "Official spreadsheets become a strategy-game map of honeycomb tiles that skips provincial averages and follows four stages, place by place: lab discovery, patents, startups and investment to scale up.",
    fr: "Des tableurs officiels deviennent une carte de jeu de stratégie en alvéoles qui laisse de côté les moyennes provinciales et suit quatre étapes, lieu par lieu : la découverte en laboratoire, les brevets, les jeunes pousses et l'investissement pour croître.",
  } as T,
  more: [
    {
      en: "Each region gets game-style scores for wealth and research, with its leading universities and federal innovation hubs marked. An alarm for inventions sold abroad is designed, but Canadian patent-office data cannot test it yet: it shows who filed, not who bought the patents later.",
      fr: "Chaque région reçoit des scores de style jeu pour la richesse et la recherche, et ses grandes universités et pôles d'innovation fédéraux sont signalés. Une alarme pour les inventions vendues à l'étranger est prévue, mais les données de l'office canadien des brevets ne permettent pas encore de la vérifier : elles montrent qui a déposé, pas qui a acheté les brevets ensuite.",
    },
    {
      en: "Use it to see where your local economy is thriving, where it is leaking opportunity, and where support such as research tax credits could do the most good.",
      fr: "Servez-vous-en pour voir où votre économie locale prospère, où elle laisse fuir des occasions, et où un soutien comme les crédits d'impôt à la recherche serait le plus utile.",
    },
  ] as T[],
  readMore: { en: "Read more", fr: "Lire la suite" } as T,
  readLess: { en: "Show less", fr: "Réduire" } as T,
  example: {
    en: "Example: a city strong in science that loses its patents abroad",
    fr: "Exemple : une ville forte en science qui perd ses brevets à l'étranger",
  } as T,
  openGuide: { en: "Open the field guide", fr: "Ouvrir le guide pratique" } as T,
  start: { en: "Start: select a hex, a city or a Wonder on the map.", fr: "Pour commencer : sélectionnez un hexagone, une ville ou une Merveille sur la carte." } as T,
};

export const STAGES4 = [
  { id: "science", icon: "lab", en: "Labs", fr: "Labos", long: { en: "Science: discoveries in labs", fr: "Science : découvertes en laboratoire" } },
  { id: "patents", icon: "shield", en: "Patents", fr: "Brevets", long: { en: "Patents & IP: protecting inventions", fr: "Brevets et PI : protéger les inventions" } },
  { id: "startups", icon: "rocket", en: "Startups", fr: "Jeunes pousses", long: { en: "Startups: launching companies", fr: "Jeunes pousses : lancer des entreprises" } },
  { id: "scaleup", icon: "growth", en: "Scale-up", fr: "Expansion", long: { en: "Scale-up & capital: helping firms grow", fr: "Expansion et capital : faire croître les entreprises" } },
] as const;

export type GuideTab = "chain" | "reach" | "yields" | "read" | "limits";

export const GUIDE = {
  title: { en: "Field guide", fr: "Guide pratique" } as T,
  subtitle: {
    en: "Three models, one question: where do Canadian ideas become companies, and where do they stall?",
    fr: "Trois modèles, une question : où les idées canadiennes deviennent-elles des entreprises, et où calent-elles?",
  } as T,
  tabs: {
    chain: { en: "1 · The chain", fr: "1 · La chaîne" },
    reach: { en: "2 · Base & reach", fr: "2 · Base et portée" },
    yields: { en: "3 · City yields", fr: "3 · Rendements" },
    read: { en: "Read the map", fr: "Lire la carte" },
    limits: { en: "Limits & sources", fr: "Limites et sources" },
  } as Record<GuideTab, T>,
  live: { en: "Live now", fr: "En service" } as T,
  pending: { en: "Pending", fr: "En attente" } as T,
  editorial: { en: "Guidance, not data", fr: "Conseils, pas des données" } as T,
  onGround: { en: "On the ground", fr: "Sur le terrain" } as T,
  ask: { en: "Questions to ask", fr: "Questions à poser" } as T,
  rule: { en: "Rule", fr: "Règle" } as T,
  regionsNow: { en: "Regions with this result today", fr: "Régions avec ce résultat aujourd'hui" } as T,
  illustrative: { en: "Illustrative shape, not a region's data", fr: "Forme illustrative, pas les données d'une région" } as T,
  showOnMap: { en: "Use it on the map", fr: "L'utiliser sur la carte" } as T,
  whyPending: { en: "Why it cannot fire yet", fr: "Pourquoi il ne peut pas encore s'activer" } as T,
};

export const CHAIN = {
  question: {
    en: "Where does an idea stall on its way from a lab to a growing company?",
    fr: "Où une idée cale-t-elle entre le laboratoire et l'entreprise en croissance?",
  } as T,
  how: {
    en: "Each stage gets a 0–100 score: its place among peers (the census metropolitan areas, or the economic regions). 50 is the middle.",
    fr: "Chaque étape reçoit un score de 0 à 100 : son rang parmi ses pairs (les RMR ou les régions économiques). 50 est le milieu.",
  } as T,
  strong: { en: "Strong: above 60", fr: "Forte : plus de 60" } as T,
  break: { en: "Break: a drop of 20 or more after a stage above 50", fr: "Rupture : une baisse de 20 ou plus après une étape au-dessus de 50" } as T,
  status: {
    en: "A diagnosis needs all four stages. {live} are scored now; {pending} wait on blocked data, so no region has a diagnosis yet.",
    fr: "Un diagnostic exige les quatre étapes. {live} sont notées aujourd'hui; {pending} attendent des données bloquées, donc aucune région n'a encore de diagnostic.",
  } as T,
  // Shown instead of `status` once every stage is scored (audit M8).
  statusLive: {
    en: "All four stages are scored, so each census metropolitan area has a diagnosis. Economic regions have none: startup and scale-up counts are not published for them.",
    fr: "Les quatre étapes sont notées : chaque RMR a donc un diagnostic. Les régions économiques n'en ont pas, car les données sur les jeunes pousses et l'expansion ne sont pas publiées pour elles.",
  } as T,
  leakNotAssessable: {
    en: "Cannot be assessed with the data the atlas has. Canadian patent-office records show who filed: only about 2% of applications filed by Canadians passed to foreign owners later, and patents filed only abroad are not in them. No region is given this diagnosis.",
    fr: "Impossible à évaluer avec les données de l'atlas. Les dossiers de l'office canadien des brevets montrent qui a déposé : environ 2 % seulement des demandes déposées par des Canadiens sont passées ensuite à des propriétaires étrangers, et les brevets déposés seulement à l'étranger n'y figurent pas. Aucune région ne reçoit ce diagnostic.",
  } as T,
  scored: { en: "{n} of {total} CMAs scored", fr: "{n} RMR sur {total} notées" } as T,
  stageWhat: {
    science: { en: "Distinct research works per person (OpenAlex, 2021–2025), and the share in the world's top 10% most cited.", fr: "Publications distinctes par habitant (OpenAlex, 2021-2025) et part dans le 10 % le plus cité au monde." },
    patents: { en: "Patent applications filed in Canada per person each year, and the share owned by Canadians.", fr: "Demandes de brevet déposées au Canada par habitant et par an, et la part détenue par des Canadiens." },
    startups: { en: "Knowledge-intensive business locations per 1,000 people, and the rate at which businesses open.", fr: "Établissements à forte intensité de savoir pour 1 000 habitants, et le taux d'ouverture d'entreprises." },
    scaleup: { en: "Business locations with 100 or more employees per 10,000 people, leaving out schools, hospitals and government (a size measure: city-level venture capital is not published).", fr: "Établissements de 100 employés ou plus pour 10 000 habitants, sans les écoles, les hôpitaux et l'administration publique (une mesure de taille : le capital de risque n'est pas publié par ville)." },
  } as Record<string, T>,
  diagnoses: [
    {
      id: "Chain works", shape: [75, 72, 70, 68],
      rule: { en: "Every stage above 60.", fr: "Toutes les étapes au-dessus de 60." },
      ground: { en: "Labs, patents, new firms and large employers all run above the national middle.", fr: "Labos, brevets, nouvelles entreprises et grands employeurs sont tous au-dessus du milieu national." },
      ask: { en: "Which stage is closest to slipping under 60? What keeps talent and capital here?", fr: "Quelle étape est la plus près de passer sous 60? Qu'est-ce qui retient ici les talents et le capital?" },
    },
    {
      id: "Science ahead of startups", shape: [78, 45, 40, 38],
      rule: { en: "A break from Science to Patents, or from Patents to Startups.", fr: "Une rupture entre Science et Brevets, ou entre Brevets et Jeunes pousses." },
      ground: { en: "Strong research output but few new firms: discoveries stay in journals.", fr: "Forte production de recherche, mais peu de nouvelles entreprises : les découvertes restent dans les revues." },
      ask: { en: "Who helps researchers file, license or spin out? Is there local pre-seed money and mentoring?", fr: "Qui aide les chercheurs à breveter, à céder des licences ou à créer une entreprise? Y a-t-il du financement et du mentorat de démarrage ici?" },
    },
    {
      id: "Patents leaking abroad", shape: [70, 72, 45, 40], leak: true,
      rule: { en: "Patent intensity above 60 while less than 40% of the IP stays owned in Canada.", fr: "Intensité de brevets au-dessus de 60 alors que moins de 40 % de la PI reste détenue au Canada." },
      ground: { en: "Inventions are patented here but end up owned elsewhere, sold or assigned to foreign firms before they become local companies.", fr: "Les inventions sont brevetées ici mais finissent détenues ailleurs, vendues ou cédées à des entreprises étrangères avant de devenir des entreprises d'ici." },
      ask: { en: "Who buys the region's IP? Could a local anchor firm, patent pool or retention programme keep it?", fr: "Qui achète la PI de la région? Une entreprise locale d'ancrage, un regroupement de brevets ou un programme de rétention pourrait-il la garder?" },
    },
    {
      id: "Startups ahead of scaleups", shape: [55, 52, 72, 42],
      rule: { en: "A break from Startups to Scale-up.", fr: "Une rupture entre Jeunes pousses et Expansion." },
      ground: { en: "Plenty of young firms, few that grow large: they stall, sell early or move.", fr: "Beaucoup de jeunes entreprises, peu qui grandissent : elles stagnent, se vendent tôt ou déménagent." },
      ask: { en: "Is growth capital available locally? Are there first customers, including public procurement?", fr: "Le capital de croissance est-il disponible ici? Y a-t-il des premiers clients, y compris les achats publics?" },
    },
    {
      id: "Growth ahead of research", shape: [35, 45, 55, 62],
      rule: { en: "Scale-up at least 20 above Science, with Science at 50 or below.", fr: "Expansion d'au moins 20 au-dessus de Science, avec Science à 50 ou moins." },
      ground: { en: "Firms grow, but the local research base is thin: ideas and talent come from elsewhere.", fr: "Les entreprises croissent, mais la base de recherche locale est mince : idées et talents viennent d'ailleurs." },
      ask: { en: "Could local firms partner with colleges and universities, here or in other regions?", fr: "Les entreprises locales pourraient-elles s'associer à des collèges et universités, ici ou ailleurs?" },
    },
    {
      id: "Low across stages / No clear break", shape: [42, 40, 44, 41],
      rule: { en: "No stage strong and no clear break.", fr: "Aucune étape forte et aucune rupture nette." },
      ground: { en: "No stage stands out; the chain is weak throughout rather than broken at one point.", fr: "Aucune étape ne se démarque; la chaîne est faible partout plutôt que rompue à un endroit." },
      ask: { en: "Which single stage would lift the others most if it improved?", fr: "Quelle étape, si elle s'améliorait, entraînerait le plus les autres?" },
    },
  ],
};

export const REACH = {
  question: {
    en: "Does federal support reach the places that already have a strong local base?",
    fr: "Le soutien fédéral atteint-il les lieux qui ont déjà une base locale solide?",
  } as T,
  base: { en: "Base: the average of Science, Patents and Startups", fr: "Base : moyenne de Science, Brevets et Jeunes pousses" } as T,
  reachDef: {
    en: "Reach: federal innovation commitments per person (Global Innovation Clusters, IRAP, Strategic Innovation Fund), as a 0–100 score. BDC and the Canada Growth Fund are not in the public disclosure data, so they are not counted.",
    fr: "Portée : engagements fédéraux d'innovation par habitant (grappes d'innovation mondiales, PARI, Fonds stratégique pour l'innovation), en score de 0 à 100. BDC et le Fonds de croissance du Canada ne figurent pas dans les données de divulgation publique : ils ne sont pas comptés.",
  } as T,
  status: {
    en: "Not computable yet: the federal reach layer is not built ({reason}).",
    fr: "Pas encore calculable : la couche de portée fédérale n'est pas construite ({reason}).",
  } as T,
  categories: [
    { id: "Strong base, strong reach", rule: { en: "Base and reach both above 60.", fr: "Base et portée au-dessus de 60." }, ground: { en: "Local strength and federal support line up.", fr: "La force locale et le soutien fédéral s'alignent." }, ask: { en: "Is the support reaching the next generation of firms, not only established ones?", fr: "Le soutien atteint-il la prochaine génération d'entreprises, et pas seulement les établies?" } },
    { id: "Base ahead of reach", rule: { en: "Base at least 25 above reach.", fr: "Base d'au moins 25 au-dessus de la portée." }, ground: { en: "A strong local base that federal programmes have not yet reached.", fr: "Une base locale solide que les programmes fédéraux n'atteignent pas encore." }, ask: { en: "Do local founders know these programmes? Who could help them apply?", fr: "Les fondateurs d'ici connaissent-ils ces programmes? Qui pourrait les aider à présenter une demande?" } },
    { id: "Reach ahead of base", rule: { en: "Reach at least 25 above base, with at least 3 active projects.", fr: "Portée d'au moins 25 au-dessus de la base, avec au moins 3 projets actifs." }, ground: { en: "Federal money arrives faster than local capacity to use it.", fr: "L'argent fédéral arrive plus vite que la capacité locale à l'utiliser." }, ask: { en: "What local capacity (talent, labs, mentors) would let this support stick?", fr: "Quelle capacité locale (talents, labos, mentors) permettrait à ce soutien de s'enraciner?" } },
    { id: "Small base", rule: { en: "Base below 40.", fr: "Base sous 40." }, ground: { en: "Little research or startup activity to build on yet.", fr: "Encore peu de recherche ou de jeunes pousses sur quoi bâtir." }, ask: { en: "What is the region's one distinctive strength to start from?", fr: "Quelle force distinctive de la région peut servir de point de départ?" } },
    { id: "In line", rule: { en: "None of the above.", fr: "Aucun des cas ci-dessus." }, ground: { en: "Support roughly matches the local base.", fr: "Le soutien correspond à peu près à la base locale." }, ask: { en: "Which lever would move both together?", fr: "Quel levier ferait progresser les deux ensemble?" } },
  ],
};

export const YIELDS = {
  question: {
    en: "What does each city bring to the table today, in four game-style yields?",
    fr: "Qu'apporte chaque ville aujourd'hui, en quatre rendements de style jeu?",
  } as T,
  names: {
    gold: { en: "Gold", fr: "Or" },
    science: { en: "Science", fr: "Science" },
    industry: { en: "Industry", fr: "Industrie" },
    growth: { en: "Growth", fr: "Croissance" },
  } as Record<string, T>,
  rule: {
    en: "A yield is never shown as a made-up number: ≈ marks an estimate, N/A means the source publishes nothing for that place, and Not available means the source is blocked.",
    fr: "Un rendement n'est jamais un chiffre inventé : ≈ marque une estimation, S.O. signifie que la source ne publie rien pour ce lieu, et Non disponible que la source est bloquée.",
  } as T,
  extra: {
    en: "Purple diamonds are University Wonders (the 25 most-cited universities). Blue diamonds are Global Innovation Cluster head offices. In the 4X view, each city shows its yields on a banner.",
    fr: "Les losanges violets sont les Merveilles universitaires (les 25 universités les plus citées). Les losanges bleus sont les sièges des grappes d'innovation mondiales. Dans la vue 4X, chaque ville affiche ses rendements sur une bannière.",
  } as T,
  open4x: { en: "Open the 4X view", fr: "Ouvrir la vue 4X" } as T,
  cities: { en: "cities", fr: "villes" } as T,
};

export const READ = {
  hex: { en: "Every hexagon covers the same ground: {km} km² ({w} km across). Big northern regions are not exaggerated.", fr: "Chaque hexagone couvre la même superficie : {km} km² ({w} km de largeur). Les grandes régions du Nord ne sont pas exagérées." } as T,
  percentile: { en: "Scores are ranks among peers, 0 to 100. 50 is the middle, not a pass mark.", fr: "Les scores sont des rangs parmi les pairs, de 0 à 100. 50 est le milieu, pas une note de passage." } as T,
  est: { en: "≈ an estimate, never ranked", fr: "≈ une estimation, jamais classée" } as T,
  na: { en: "N/A nothing published for this place, never a zero", fr: "S.O. rien de publié pour ce lieu, jamais zéro" } as T,
  blocked: { en: "Not available the source is blocked; the reason is listed", fr: "Non disponible la source est bloquée; la raison est indiquée" } as T,
  dagger: { en: "† GDP uses older city boundaries than population", fr: "† le PIB repose sur des limites de ville plus anciennes que la population" } as T,
  insetBtn: { en: "Open the Windsor–Québec 10 km view", fr: "Ouvrir la vue à 10 km de Windsor–Québec" } as T,
  insets: { en: "Three corridors (Windsor–Québec, BC coast, Calgary–Edmonton) have a 10 km detail layer: use the ·10 buttons.", fr: "Trois corridors (Windsor–Québec, côte de la C.-B., Calgary–Edmonton) ont une couche détaillée à 10 km : utilisez les boutons ·10." } as T,
  steps: [
    { icon: "lens", en: ["Pick a lens", "Colour the map by one measure."], fr: ["Choisissez une lentille", "Colorez la carte selon une mesure."] },
    { icon: "pin", en: ["Inspect a place", "Every figure, with year and source."], fr: ["Examinez un lieu", "Chaque chiffre, avec année et source."] },
    { icon: "compare", en: ["Compare", "Rankings and the Region Explorer."], fr: ["Comparez", "Classements et explorateur de régions."] },
  ],
};

// "Reading the numbers": plain-language notes on how to read official statistics, adapted from the
// data-literacy entries of canciv's Codex (github.com/suhailkhalid/canciv, MIT; after Karpathy's usaciv).
// Words only: no figures here, so nothing to source beyond the definitions linked.
export const NUMBERS = {
  title: { en: "Reading the numbers", fr: "Lire les chiffres" } as T,
  intro: {
    en: "Seven habits that keep a map of official statistics honest.",
    fr: "Sept réflexes pour lire honnêtement une carte de statistiques officielles.",
  } as T,
  credit: {
    en: "Adapted from the Codex of canciv by Suhail Khalid (MIT), itself after Andrej Karpathy's usaciv.",
    fr: "Adapté du Codex de canciv de Suhail Khalid (MIT), lui-même inspiré d'usaciv d'Andrej Karpathy.",
  } as T,
  items: [
    {
      id: "kinds",
      title: { en: "Counts, estimates and surveys", fr: "Dénombrements, estimations et enquêtes" },
      body: {
        en: "A census counts everyone once every five years. Population estimates update it each year from births, deaths and migration. Surveys ask a sample and carry sampling error. Each lens says which kind it uses; the atlas shows published figures only and marks its own estimates with ≈.",
        fr: "Le recensement dénombre tout le monde tous les cinq ans. Les estimations de population le mettent à jour chaque année à partir des naissances, des décès et des migrations. Les enquêtes interrogent un échantillon et comportent une erreur d'échantillonnage. Chaque lentille indique le type utilisé; l'atlas ne montre que des chiffres publiés et marque ses propres estimations d'un ≈.",
      },
      link: { en: "https://www12.statcan.gc.ca/census-recensement/index-eng.cfm", fr: "https://www12.statcan.gc.ca/census-recensement/index-fra.cfm" },
      linkLabel: { en: "Statistics Canada: Census of Population", fr: "Statistique Canada : Recensement de la population" },
    },
    {
      id: "places",
      title: { en: "CMA, CA and economic region", fr: "RMR, AR et région économique" },
      body: {
        en: "A census metropolitan area (CMA) is a large urban area and the places tied to it by commuting; a census agglomeration (CA) is a smaller one. Economic regions group whole census divisions and cover all of Canada, including the land outside cities. A CMA can cross a provincial border (Ottawa – Gatineau).",
        fr: "Une région métropolitaine de recensement (RMR) est une grande zone urbaine et les lieux qui y sont liés par les déplacements domicile-travail; une agglomération de recensement (AR) est plus petite. Les régions économiques regroupent des divisions de recensement entières et couvrent tout le Canada, y compris hors des villes. Une RMR peut chevaucher une frontière provinciale (Ottawa – Gatineau).",
      },
      link: { en: "https://www12.statcan.gc.ca/census-recensement/2021/ref/dict/index-eng.cfm", fr: "https://www12.statcan.gc.ca/census-recensement/2021/ref/dict/index-fra.cfm" },
      linkLabel: { en: "Census Dictionary 2021", fr: "Dictionnaire du recensement 2021" },
    },
    {
      id: "rates",
      title: { en: "Per person, not totals", fr: "Par personne, pas en totaux" },
      body: {
        en: "Big places have more of everything, so the atlas divides by population (per person, per 1,000, per 100,000). Rates for small places swing more from year to year: one large grant or company can move them a lot.",
        fr: "Les grands lieux ont plus de tout; l'atlas divise donc par la population (par personne, pour 1 000, pour 100 000). Les taux des petits lieux varient davantage d'une année à l'autre : une seule grosse subvention ou entreprise peut les déplacer beaucoup.",
      },
    },
    {
      id: "classes",
      title: { en: "Five equal-sized groups", fr: "Cinq groupes de même taille" },
      body: {
        en: "Each colour holds about the same number of places, ranked by value. The darkest group is the top fifth, not a pass mark, and two places on either side of a boundary can be almost equal.",
        fr: "Chaque couleur regroupe à peu près le même nombre de lieux, classés selon leur valeur. Le groupe le plus foncé est le cinquième supérieur, pas une note de passage, et deux lieux de part et d'autre d'une limite peuvent être presque égaux.",
      },
    },
    {
      id: "vintage",
      title: { en: "Every figure has a year", fr: "Chaque chiffre a une année" },
      body: {
        en: "Sources are published at different times, so one place can show GDP for one year and population for another. The year sits next to every figure, and agencies revise past numbers: a later release can differ.",
        fr: "Les sources paraissent à des moments différents; un même lieu peut donc afficher le PIB d'une année et la population d'une autre. L'année figure à côté de chaque chiffre, et les organismes révisent les données passées : une publication ultérieure peut différer.",
      },
    },
    {
      id: "where",
      title: { en: "Money is counted where it is booked", fr: "L'argent est compté là où il est inscrit" },
      body: {
        en: "Grants are counted at the institution that receives them and venture capital in the province where the company is based. Research by government bodies headquartered in capitals is reported as a government total rather than credited to that city. Work done elsewhere, in a field station or a branch lab, is not moved to where it happens.",
        fr: "Les subventions sont comptées à l'établissement qui les reçoit, et le capital de risque dans la province où l'entreprise est établie. La recherche des organismes publics dont le siège est dans une capitale est présentée comme un total gouvernemental plutôt qu'attribuée à cette ville. Le travail fait ailleurs, dans une station de terrain ou un laboratoire secondaire, n'est pas déplacé là où il a lieu.",
      },
    },
    {
      id: "cause",
      title: { en: "Together is not because", fr: "Ensemble ne veut pas dire à cause de" },
      body: {
        en: "Two measures that rise together in the same places do not show that one causes the other; both may follow city size, a university or an industry. The atlas describes where things are, not why.",
        fr: "Deux mesures qui augmentent ensemble aux mêmes endroits ne montrent pas que l'une cause l'autre; les deux peuvent suivre la taille de la ville, une université ou une industrie. L'atlas décrit où se trouvent les choses, pas pourquoi.",
      },
    },
  ] as { id: string; title: T; body: T; link?: T; linkLabel?: T }[],
};
