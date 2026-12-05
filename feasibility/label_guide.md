# Codebook: reading an Item 1.03 8-K

Each record is one SEC registrant ("the registrant", named in `name`) and the text of the bankruptcy section of an 8-K it filed. Record what the text says. Do not use outside knowledge about the company, and do not guess.

## Fields to return for every record

| Field | Allowed values |
|---|---|
| `id` | copied exactly from the record |
| `debtor` | `registrant`, `subsidiary_only`, `affiliate_only`, `not_an_event`, `unclear` |
| `proceeding` | `chapter11`, `chapter7`, `chapter15_or_foreign`, `receivership`, `assignment_or_liquidation`, `none`, `unclear` |
| `stage` | `commencement`, `later_stage`, `unclear` |
| `petition_date` | `YYYY-MM-DD` or `null` |
| `evidence` | at most 15 words copied from the text that support `debtor` |

## `debtor`

- `registrant`: the registrant itself is in the proceeding: it filed (or had filed against it) a bankruptcy petition, a receiver, trustee or liquidator was appointed over it, or it made an assignment for the benefit of creditors or entered a court creditor arrangement. This includes "the Company and certain of its subsidiaries filed". "The Company" means the registrant unless the text defines it otherwise.
- `subsidiary_only`: only one or more subsidiaries of the registrant are in the proceeding and the text does not say the registrant itself is.
- `affiliate_only`: the entity in the proceeding is a parent, sponsor, general partner, manager, customer or other related party, not the registrant and not its subsidiary.
- `not_an_event`: no insolvency proceeding of anyone is reported under this item. Examples: the item number is a typing error for another item; a solvent shell or blank-check company winding up voluntarily; a cross-reference with nothing behind it.
- `unclear`: the text does not let you tell.

## `proceeding`

The kind of proceeding the `debtor` entity is in. An involuntary petition counts as the chapter it was filed under. Use `none` only with `not_an_event`.

## `stage`

- `commencement`: the filing reports that the proceeding has started or is about to (petition filed, receiver appointed, intention to file within days).
- `later_stage`: the filing reports something after the start: plan confirmed, plan effective or emergence, conversion to Chapter 7, dismissal, sale order, final decree.

## `petition_date`

The date the debtor's proceeding started (petition filed, receiver or liquidator appointed), if the text states it. For a `later_stage` filing, give the original petition date if the text mentions it ("As previously disclosed, on April 29, 2014, the Company filed..."). If the text gives no start date, return `null`. Never return the date of plan confirmation, of the 8-K, or of a financing agreement.

## Text layout

The text starts at the Item 1.03 heading where one was found. Text after `[ELSEWHERE IN THE FILING]` is a second excerpt from the same filing, included when the section itself only cross-refers to another item. Excerpts are cut at a fixed length, so they may stop mid-sentence.
