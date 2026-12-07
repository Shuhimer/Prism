# Add data

**English** · [한국어](add-data.ko.md)

Open a workspace from Home and go to **Data → Data management**. The drop zone at the top stays available after you register your first dataset.

| Where is your data? | How to add it |
| --- | --- |
| CSV, JSON, JSONL/NDJSON, Parquet, or Excel on your computer | Drop the file or choose **Upload data**. |
| Cells copied from a spreadsheet, CSV text, or a JSON array | Choose **Paste data**. |
| A registered database, API, or object store | Choose **Import / Connect**, then a saved connection. |
| A large file your administrator placed on the server | In **Import / Connect**, open advanced file import and enter the relative path your administrator supplied. |

![Data management shows the upload area, dataset inventory, and selected source details](../../images/en-guide/data-management.webp)

## Upload a file or paste a table

- Register one file at a time. Prism reads the first worksheet of an Excel file. Use one object per line for JSONL or an array of flat objects for JSON.
- When pasting, check the dataset name and whether the first row contains column names. The preview shows up to five rows and 12 columns. Importing registers the full input, including columns outside the preview.
- Pasted data supports up to 2 MiB, 10,000 data rows, and one million cells. Save larger inputs as files. Browser uploads support up to 5 GiB, subject to a lower installation limit.

## Use a connection

Choose a connection that an administrator has registered in Settings. For SQL, inspect the available tables, enter a query and parameters, run **Test SQL**, and review the results before confirming registration. For an API, choose an allowed resource. For object storage, choose an object key. [Register a connected dataset](../query-datasets.md) · [SQL parameters and refresh](../sql-refresh.md)

## Check the result

Search the inventory by name or filter to source or derived datasets. Select a dataset to see its row and column counts in the details panel on desktop or in the detail view on smaller screens. From the same view you can explore the dataset, run basic statistics, or open it in preparation.

If dates or numbers were inferred as text, open type correction in the source dataset details. Review suggestions or set the type manually. Compare the old and new values for digit-only dates and codes with leading zeros.

Server import jobs continue when you leave the screen. If the dataset does not appear, open **Import / Connect → Recent server tasks** and check the job status and output name. [Distributions and column types](../data-exploration.md) · [User guide](../user-guide.md)
