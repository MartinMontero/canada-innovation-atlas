// Words for the About card and the Field guide (EN/FR). No statistic is written here: every count
// shown next to these words is computed from the bundle in FieldGuide.tsx / AboutCard.tsx.
// Guidance under "On the ground" and "Questions to ask" is editorial, not data, and is labelled so.

import type { Lang } from "./types";

type T = Record<Lang, string>;

export const ABOUT = {
  title: { en: "About this atlas", fr: "À propos de cet atlas" } as T,
  lead: {
    en: "A free, interactive map that turns government spreadsheets into a strategy-game board of honeycomb tiles, showing where Canadian ideas take off and where they get stuck.",
    fr: "Une carte interactive et gratuite qui transforme des tableurs gouvernementaux en plateau de jeu de stratégie fait d'alvéoles, pour montrer où les idées canadiennes décollent et où elles restent coincées.",
  } as T,
  stagesLabel: { en: "Four stages from idea to company", fr: "Quatre étapes, de l'idée à l'entreprise" } as T,
  more: [
    {
      en: "Instead of hiding local realities behind provincial averages, it zooms into Canada's cities and regions and follows the four stages that bring ideas to life: discoveries in labs, patents that protect them, startups that launch them, and investment that helps local firms scale up.",
      fr: "Plutôt que de cacher les réalités locales derrière des moyennes provinciales, elle s'approche des villes et des régions du Canada et suit les quatre étapes qui donnent vie aux idées : les découvertes en laboratoire, les brevets qui les protègent, les jeunes pousses qui les lancent et l'investissement qui aide les entreprises locales à prendre de l'ampleur.",
    },
    {
      en: "Each place shows game-style scores for local wealth, research, industry and growth, marks leading universities and federally funded innovation cluster head offices, and is built to raise an alarm when a community's inventions stall or are sold to foreign buyers instead of staying in Canada. That alarm switches on once patent data is available.",
      fr: "Chaque lieu affiche des scores de style jeu pour la richesse, la recherche, l'industrie et la croissance, signale les grandes universités et les sièges des grappes d'innovation financées par le fédéral, et est conçu pour sonner l'alarme quand les inventions d'une collectivité stagnent ou sont vendues à l'étranger au lieu de rester au Canada. Cette alarme s'activera dès que les données sur les brevets seront disponibles.",
    },
    {
      en: "Why it matters: Canada funds world-class research and educates top talent, but has long struggled to turn those discoveries into homegrown companies and well-paid jobs.",
      fr: "Pourquoi c'est important : le Canada finance une recherche de calibre mondial et forme des talents de premier plan, mais peine depuis longtemps à transformer ces découvertes en entreprises d'ici et en emplois bien rémunérés.",
    },
    {
      en: "By laying the facts out in plain view, the atlas gives citizens, founders and community leaders an easy magnifying glass: where a regional economy is thriving, where it is leaking opportunity, and where support such as research tax credits could make the biggest difference.",
      fr: "En exposant les faits au grand jour, l'atlas offre aux citoyens, aux fondateurs et aux leaders locaux une loupe simple : où l'économie régionale prospère, où elle laisse fuir des occasions, et où un soutien comme les crédits d'impôt à la recherche pourrait faire la plus grande différence.",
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
  scored: { en: "{n} of {total} CMAs scored", fr: "{n} RMR sur {total} notées" } as T,
  stageWhat: {
    science: { en: "Distinct research works per person (OpenAlex, 2021–2025), and the share in the world's top 10% most cited.", fr: "Publications distinctes par habitant (OpenAlex, 2021-2025) et part dans le 10 % le plus cité au monde." },
    patents: { en: "Patents per person and how much of the IP stays owned in Canada.", fr: "Brevets par habitant et part de la PI qui reste détenue au Canada." },
    startups: { en: "Employer business locations per 1,000 people, overall and in knowledge-intensive industries.", fr: "Établissements employeurs pour 1 000 habitants, au total et dans les industries à forte intensité de savoir." },
    scaleup: { en: "Venture capital and fast-growing firms.", fr: "Capital de risque et entreprises à forte croissance." },
  } as Record<string, T>,
  diagnoses: [
    {
      id: "Chain works", shape: [75, 72, 70, 68],
      rule: { en: "Every stage above 60.", fr: "Toutes les étapes au-dessus de 60." },
      ground: { en: "Labs, patents, new firms and growth capital all run above the national middle.", fr: "Labos, brevets, nouvelles entreprises et capital de croissance sont tous au-dessus du milieu national." },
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
    en: "Reach: federal innovation programmes per person (Global Innovation Clusters, IRAP, Strategic Innovation Fund, BDC / Canada Growth Fund), as a 0–100 score",
    fr: "Portée : programmes fédéraux d'innovation par habitant (grappes d'innovation mondiales, PARI, Fonds stratégique pour l'innovation, BDC / Fonds de croissance du Canada), en score de 0 à 100",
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
