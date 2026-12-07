# Draft request: custom regional business-dynamics table (Statistics Canada)

Status: **not sent.** The owner sends it; Claude does not send messages on the owner's behalf.
Prepared 2026-12-06 from the research framework (`Canadian_Innovation_Atlas_Analytical_Framework.md`, sections 7 and 13).
Follow-up row: [FOLLOW_UP_SOURCES.md](FOLLOW_UP_SOURCES.md) row 6.

## Where to send it

- Statistics Canada says its Statistical Information Services team produces custom tables
  ("custom data tables tailored to user needs"):
  https://www.statcan.gc.ca/en/customized-products-services/statistical-information-services
- That page's "Contact us" link goes to https://www.statcan.gc.ca/en/reference/refcentre/index, which lists:
  - online form: https://www.statcan.gc.ca/en/reference/refcentre/form
  - e-mail: infostats@statcan.gc.ca
  - telephone (toll free): 1-800-263-1136, Monday to Friday, 8:30 am to 4:30 pm
- The old link `https://www.statcan.gc.ca/en/services/custom` returned HTTP 503 ("technical difficulties")
  on 2026-12-06. The pages above loaded normally the same day.

Neither page states a price or turnaround time. Ask for a quote and timeline before agreeing to anything.

## Message (edit before sending)

> Subject: Custom table request: employer-enterprise births, active stock and high-growth enterprises by CMA/CA
>
> Hello,
>
> I am building the Atlas of Canadian Innovation, a public, non-commercial map of innovation activity across
> Canadian regions, built from public sources including Statistics Canada tables under the Open Licence. I would like a quote
> and timeline for a custom table that public tables do not cover on a single geography and window.
>
> **Geography:** census metropolitan areas and census agglomerations, 2021 Standard Geographical Classification,
> one consistent vintage across every year. If CMA/CA is not feasible, economic regions (2021) would be a
> useful alternative.
>
> **Population:** employer enterprises (enterprises with at least one employee). Please advise how an
> enterprise operating in several CMAs/CAs is assigned (for example, by head-office location or by
> employment share).
>
> **Measures, for each geography and year:**
> 1. Employer-enterprise births (new enterprises, not new locations of existing enterprises).
> 2. The active employer-enterprise stock that births and high-growth counts should be compared against.
> 3. High-growth enterprise counts over three-year windows, under both the employment definition and the
>    revenue definition, with the eligible denominator for each (the enterprises meeting the starting-size
>    threshold).
>
> **Industry:** all industries combined, and by two-digit NAICS where disclosure rules allow.
>
> **Period:** the most recent three-year windows available, and the same windows for every geography.
>
> **Confidentiality:** please apply Statistics Canada's own suppression. We will publish suppressed cells as
> not available and will not try to estimate them.
>
> We would also like to know the licence terms for publishing the resulting table, and how to cite it.
>
> Thank you,
> [name, organisation, contact details]

## What happens when the table arrives

1. Save the files to a folder outside the repository and tell Claude where they are.
2. Claude registers them in `data/raw/` with provenance (source, table description, vintage, SHA-256) and
   records the licence terms in `data/manifest.json`.
3. The Innovation Chain layer stays hidden until the table covers every core stage on one geography and window
   (docs/STAGES.md). Suppressed cells stay N/A.
