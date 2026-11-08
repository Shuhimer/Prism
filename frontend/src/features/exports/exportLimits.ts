/** XLSX format bounds; CSV/JSON/Parquet and dataset column counts are unaffected. */
export const EXCEL_DATA_ROWS=1_048_575;
export const EXCEL_COLUMNS=16_384;
export function excelExportIssue(rows:number,columns:number):string|null {
  if(rows>EXCEL_DATA_ROWS)return 'Excel 한 시트는 헤더를 포함해 1,048,576행까지입니다. Parquet 또는 CSV로 내보내 주세요.';
  if(columns>EXCEL_COLUMNS)return 'Excel supports at most 16,384 columns. Choose CSV or Parquet.';
  return null;
}
