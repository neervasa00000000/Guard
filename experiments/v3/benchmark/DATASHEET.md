# Datasheet

This note follows the datasheet questions for the tables in `experiments/v3`. It does not release name strings.

## Motivation

The tables measure how much a published redaction width narrows a public name list. They support a benchmark of defences. They are not a product evaluation and they are not about any private document.

## Composition

The census scores use the top 50,000 alphabetic surnames in the 2010 US Census Bureau file, sha256 `6b4933178060b4e5ac8dd9a611ec15472d35eab98fe9027474bc5ccc5b7a8708`. The prior is the census count. Eighteen cells cross six study fonts with sizes 12, 16, and 24 px. The geometry cache matches a rebuild with Pillow 13.0.0 and RAQM 0.11.0.

SSA given names are the national Social Security Administration files, all years in the zip through 2020 and both sexes, top 50,000 alphabetic names. The official zip returned HTTP 403 from the compute VM. The bytes used are the copy at `hackerb9/ssa-baby-names` `raw-data/names.zip`, sha256 `67cf9c3fbbbcc18994cc071417267c48545130131112bcda83a9a36b2abcbc7e`. They are a work of the US government.

Synthetic full names are the 50,000 largest products of the top 1,000 SSA given-name priors and the top 5,000 census surname priors. The strings are not stored.

Arezzo surnames are the 16,648 alphabetic surnames in Comune di Arezzo, "Statistica sulla frequenza dei cognomi censiti nel Comune di Arezzo al 31/12/2017", modified 2018-07-03. The zip bundles CC BY 2.0 IT. The EU portal label says CC BY 4.0. This is one municipality, not a national list. Attribution: Comune di Arezzo.

The external tool is unredact at commit `196cc322d980666782e23a6e26aba9712ca4c6d1`, using that repository's own surname list. The clone was deleted with the VM and is not in this tree.

No court PDFs and no other real documents were downloaded for this run.

## What is not released

Name strings, the census file, the font files, the Arezzo download, and the SSA zip are not written into the result tables. The tables contain counts, widths, rates, and font names.

## Collection and preprocessing

Census and SSA counts are summed and renamed to title case. Arezzo counts for the same spelling are summed. The second Arezzo field, whose values are S and N, is ignored. Geometry is the layout box from Pillow `getbbox` with anchor `ls`, plus one pixel on each side. Kerning off uses Pillow's BASIC layout instead of RAQM.

## Uses

The tables compare defences under the stated attacker. They should not be read as the risk for a person, a document, or a jurisdiction that was not in the list.

## Maintenance

The harness commit recorded by `git rev-parse HEAD` is `6cd26fcb468237dbbef32d6c981cb4502abe64a4`. The `experiments/v3` tree is untracked, so that commit does not contain these scripts.
