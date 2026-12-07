# Draft request: written permission to use CAIN directory data

Status: **not sent.** The owner sends it; Claude does not send messages on the owner's behalf.
Prepared 2026-12-06. Follow-up row: [FOLLOW_UP_SOURCES.md](FOLLOW_UP_SOURCES.md) row 7.

## Why permission is needed

CAIN is the Canadian Accelerator and Incubator Network Association, a registered not-for-profit
(registration no. S0073437). Its member directory lists accelerators and incubators by city:
https://cainetwork.ca/directory

Its Terms of Service (version 1.0, effective 2026-08-28, read again 2026-12-06): https://cainetwork.ca/terms

- Section 3 forbids, without CAIN's written permission: scraping or bulk-extracting the directory or research
  dataset by automated means; reselling or redistributing the data; and using the data to train or fine-tune
  AI or machine-learning models. Building a competing directory, CRM or network service needs written consent.
- Section 5: users may use the content for their own organisation's purposes and share public reports with
  attribution. Bulk extraction or republishing substantial portions needs written permission.
- Section 12: contact hello@cainetwork.ca.

The atlas would publish counts derived from the directory and would put directory text in the "Ask the atlas"
search index. Both go beyond section 5, so the atlas does not read or copy the directory until CAIN agrees in writing.

## Message (edit before sending)

> To: hello@cainetwork.ca
> Subject: Permission request: using the CAIN member directory in the Atlas of Canadian Innovation
>
> Hello,
>
> I am building the Atlas of Canadian Innovation, a free, public, non-commercial map of innovation activity
> across Canadian regions. Every figure it shows is traced to its source, with a link and the date it was
> collected. I would like to include accelerators and incubators, and your member directory is the best
> national list I have found.
>
> Your Terms of Service (sections 3 and 5) require written permission for what I have in mind, so I am asking
> before using anything. Specifically, may the atlas:
>
> 1. Obtain the directory's organisation names, types, cities and profile links, preferably as a file you
>    provide rather than by automated collection?
> 2. Publish counts of accelerators and incubators by metropolitan area and economic region, with attribution
>    to CAIN and a link to your directory?
> 3. Show each organisation's name, city and a link back to its CAIN profile when a user selects a region?
> 4. Include short directory entries (name, type, city, link) in the atlas's question-answering search, which
>    retrieves and quotes published text with a citation? The data would not be used to train or fine-tune any
>    AI model.
>
> The atlas would not resell the data, build a directory or networking service, or republish the full
> directory. I would follow any attribution wording, update schedule or limits you prefer, and remove the data
> on request.
>
> If a separate agreement applies (for example, the research dataset or Startup Tracker data services), I
> would be glad to hear about it.
>
> Thank you,
> [name, organisation, contact details]

## What happens after a reply

1. Save CAIN's written reply, and any file they send, outside the repository, then tell Claude the folder.
2. Claude records the permission terms (scope, attribution, date, any limits) in `data/manifest.json` and
   `data/ISSUES.md`, registers the file in `data/raw/`, and builds only what the reply allows.
3. If CAIN declines or does not answer, the directory stays out of the atlas.
