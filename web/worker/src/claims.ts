// Claim shapes the cards never state on their own: ranks, comparisons, ratios and changes over time (spec §4 rules 2 and
// 5; fix2 R2-I4, fix4 R4-1/R4-2, fix5 R5-1..R5-3). Classes are closed by word shape and stems, with short exclusion lists
// for common words of the same shape. No I/O.

// JavaScript's \b is ASCII-only even with the u flag ("élevé," has no \b after é), so word edges use Unicode lookarounds.
export const B0 = "(?<![\\p{L}\\p{N}])";
export const B1 = "(?![\\p{L}\\p{N}])";
export const W = (alt: string) => new RegExp(`${B0}(?:${alt})${B1}`, "iu");
const L = "\\p{L}*";   // the rest of a stem's word
const NUMBER_AHEAD = "[$€£≈−-]?\\s*\\d";

// ---- Ranks (R2-I4, R5-1) ----
// Any "-est" word of 6+ letters is a superlative, except these non-superlatives of the same shape.
const NOT_EST = "interest|forest|request|honest|modest|earnest|contest|protest|suggest|invest|harvest|manifest|digest|priest|" +
  "arrest|conquest|inquest|behest|everest|budapest|bucharest|southwest|northwest|southeast|northeast|midwest|attest|detest|" +
  "divest|infest|unrest|bequest|tempest|pretest|retest";
export const SUPERLATIVE = W(`(?!(?:${NOT_EST})${B1})\\p{L}{3,}est|` +
  "most|least|first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|twelfth|\\d+(?:st|nd|rd|th)|" +
  "last|top|leading|best|worst|ranks?|ranked|no\\.\\s*1|number one|numéro un|" +
  "(?:le|la|les|l['’])\\s*(?:plus|moins|mieux)\\s+\\p{L}+|(?:le|la|les)\\s+meilleure?s?|le\\s+pire|en tête|" +
  "premi(?:er|ère)s?|seconde?s?|(?:deux|trois|quatr|cinqu|six|sept|huit|neuv|dix)i[èe]mes?|\\d+(?:er|re|e|[èe]me)|" +
  "derni(?:er|ère)s?|meilleure?s?|pire|classée?s?|rang");
/** "79th percentile", "79e centile": an ordinal that names a percentile value, not a rank (R5-6). */
export const PERCENTILE_ORDINAL = /^(\d+)(?:st|nd|rd|th|e|[èe]me)\s+(?:percentile|centile)/iu;

// ---- Comparisons with a direction (R4-1, R5-2) ----
// "out-" verbs (outpace, outrank, out-earn ...) are one class: any "out" word except common nouns of the same shape.
const OUT_VERB = "out-\\p{L}+|out(?!come|put|side|look|line|reach|lier|standing|let|break|door|fit|sourc|law|rage|right|set|" +
  "skirt|post|patient|bound|cast|dated|going|spoken|ward|er|most|age|flow|ta|cry|landish)\\p{L}{3,}";
export const GREATER = W(`${OUT_VERB}|exceed${L}|surpass${L}|overtak${L}|overtook|overshadow${L}|overshoot${L}|domin${L}|` +
  `beat(?:s|ing)?|leads?|led|top(?:s|ped|ping)|dwarf${L}|eclips${L}|leapfrog${L}|edg(?:e|es|ed|ing)(?:\\s+out)?|` +
  `best(?:s|ed)|better(?:s|ed)?|trump${L}|pr[ée]c[eéè]d${L}|superior to|(?:is|are|was|were)\\s+(?:well\\s+)?over|` +
  `tower${L}\\s+over|ahead of|above|higher|greater|larger|bigger|richer|stronger|faster|more[^.]{0,40}?than|` +
  `devan[cç]${L}|devant|dépass${L}|exc[èé]d${L}|distanc${L}|l['’]emporte sur|(?:fait\\s+)?mieux que|bat|battu|battent|` +
  "en tête|supérieur\\p{L}*|au-dessus|plus(?!\\s+(?:bas|basse|bass?es|faibles?|petite?s?))[^.]{0,40}?que");
export const LESSER = W(`trail${L}|lag${L}|underperform${L}|short of|behind|below|lower|smaller|poorer|weaker|slower|worse|` +
  `inferior to|(?:less|fewer)[^.]{0,40}?than|inférieur${L}|en dessous|derrière|à la traîne|moins[^.]{0,40}?que|` +
  "plus\\s+(?:bas(?:se)?s?|faibles?|petite?s?)\\s+que");
/** Any other "<word>er than" is a comparison of unknown direction (R4-1); "other than", "rather than" are not. */
export const UNKNOWN_CMP = W("(?!(?:oth|rath|high|great|larg|bigg|rich|strong|fast|low|small|poor|weak|slow|few)er\\s)\\p{L}+er\\s+than");
export const RATIO = W("twice|double|half|moitié");
/** Words that put the compared item before the subject ("Compared with A, B is higher"): the subject-first direction rule
 *  cannot be applied, so a comparison with one of these fails (found in round-4 probing). */
export const COMPARE_FRAME = W(`compar${L}|relative to|versus|vs\\.?|unlike|against|whereas|while|par rapport|` +
  "contrairement|face à|alors que|tandis que");
/** A negator turns a comparison around ("not higher", "no lower"): never checkable (R5-2). */
export const NEGATION = new RegExp(`${W("not|no|never|ne|pas|jamais").source}|n['’]t${B1}`, "iu");
/** Equality between two values (R5-2): fails when two cited entries supply values. */
export const EQUAL = W("on par|similar|comparable|close to|equal to|the same as|identical|roughly equal|à égalité|" +
  "semblables?|proches? de|égale?s? à|(?:le|la|les)\\s+mêmes?\\s+que");
// Shape-level comparatives (R5-2), judged only in a sentence whose values come from two different cited entries: any
// "-er" adjective (EN) or "more/less/plus/moins <word>" counts unless it is followed by its "than"/"que". Common "-er"
// words that are not comparatives, and any word a cited entry itself uses, are skipped.
const NOT_ER = "other|rather|number|under|after|over|never|ever|however|whether|either|neither|together|quarter|order|" +
  "member|partner|paper|water|border|center|register|minister|cluster|customer|manager|employer|owner|worker|researcher|" +
  "matter|letter|power|offer|consumer|provider|producer|leader|computer|cancer|summer|winter|september|october|november|" +
  "december|chapter|officer|transfer|master|corner|answer|founder|investor|lender|frontier|premier|per|" +
  "deliver|consider|cover|discover|gather|enter|encounter|remember|" +   // final review A1
  "layer|marker|filter|header|user";   // live test 2026-12-07: "the International patents layer"
export const ER_WORD = W(`(?!(?:${NOT_ER})${B1})\\p{L}{3,}er`);
export const MORE_WORD = W("(?:more|less|plus|moins)\\s+\\p{L}+");
/** Bare position words with no "of"/"sur" after them ("St. John's is ahead", "comes out on top", "en avance"): a
 *  comparison whose other side is unstated (final review A1). */
export const BARE_LEAD = W("ahead(?!\\s+of)|in\\s+front(?!\\s+of)|on\\s+top(?!\\s+of)|en\\s+avance(?!\\s+sur)");
export const THAN_AFTER = /^[^.;]{0,60}?(?<![\p{L}])(?:than|que)(?![\p{L}])/iu;

// ---- Ratios: computed values (R3-C5, R4-2) ----
export const RATIO_VERB = W(`doubl${L}|tripl${L}|quadrupl${L}|halv${L}|\\p{L}*fold|\\d+-fold|d[ée]cupl${L}|` +
  `multipli${L}\\s+(?:par|by)|de moitié`);

// ---- Changes over time (R4-2, R5-3): no card states one (cards show one period) ----
const TREND_WORDS = `grew|grow(?:s|ing|th)?\\s+to|is growing|rose|ris(?:e|es|en|ing)|fell|fall(?:s|en|ing)?|declin${L}|` +
  `increas${L}|decreas${L}|jump${L}|dropp${L}|drops?|climb${L}|surg${L}|soar${L}|plung${L}|shrank|shrunk|shrink${L}|` +
  `expand${L}\\s+to|contract${L}\\s+to|slip${L}|dip(?:s|ped|ping)?|tumbl${L}|tick${L}\\s+(?:up|down)|slump${L}|spik${L}|` +
  `balloon${L}|soften${L}|accelerat${L}|slow${L}|retreat${L}|improv${L}|weaken${L}|strengthen${L}|gain${L}|` +
  `record|new high|new low|all-time|peak${L}|trough|bounced back|rebound${L}|recover${L}|` +
  `augment${L}|diminu${L}|baiss${L}|hauss${L}|progress${L}|recul${L}|croissance\\s+de|en croissance|a\\s+crû|chut${L}|` +
  `grimp${L}|accru${L}|bondi|fléchi|repli${L}|gliss${L}|atteint|sommet|creux|en hausse|en baisse`;
// A verb-like word followed within three words by to/by/from and a number ("edged up to $21", "has grown to ...").
const NOT_VERB = "between|when|then|seven|eleven|even|often|open|women|citizen|given|been|seen|ten|men|kitchen|garden|" +
  "green|screen|queen|teen|thing|nothing|something|anything|everything|during|ceiling|king|spring|string|bring";
const VERB_TO_NUMBER = `(?!(?:${NOT_VERB})${B1})(?:\\p{L}{2,}(?:ed|en|ing)|rose|risen|fell|fallen|grew|grown|went|sank|sunk|` +
  `slid|shrank|shrunk|hit|reached|came)(?=(?:\\s+[^\\s\\d$€≈]+){0,3}?\\s+(?:to|by|from)\\s+${NUMBER_AHEAD})`;
// FR: auxiliary + participle followed within three words by de/à/jusqu'à/par and a number ("est passé à 21").
const FR_PARTICIPLE = `(?:a|ont|est|sont|s['’]est|se sont)\\s+(?!été${B1})\\p{L}{2,}(?:é|ée|és|ées|i|ie|is|u|ue|us)` +
  `(?=(?:\\s+[^\\s\\d$€≈]+){0,3}?\\s+(?:de|à|jusqu['’]à|par)\\s+${NUMBER_AHEAD})`;
// "up/down" as a change: "up from", "down on the year", "was down", ", down sharply".
const UP_DOWN = "(?:up|down|higher|lower)(?=\\s+(?:from|on|over|year))|(?<=(?:is|was|are|were|went|came)\\s+)(?:up|down)|" +
  "(?<=(?:^|[,;(])\\s*)(?:up|down)";
// "from <number> to <number>", unless both are years (a period such as "from 2021 to 2025").
const FROM_TO = `from(?=\\s+(?!(?:19|20)\\d\\d\\s+to\\s+(?:19|20)\\d\\d(?!\\d))${NUMBER_AHEAD}[^.;]{0,30}?\\s+to\\s+${NUMBER_AHEAD})`;
export const TREND = W([TREND_WORDS, VERB_TO_NUMBER, FR_PARTICIPLE, UP_DOWN, FROM_TO].join("|"));
