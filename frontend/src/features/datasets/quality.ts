export type DatasetQuality = {
 scope:'full_output'|'preview_sample';status?:string;method?:string;full_data_validated?:boolean;
 inputs?:{dataset_id:string;version_id?:string;status?:string;rows?:number;columns?:{name:string;dtype?:string;missing?:number}[]}[];
 output?:{rows:number;columns:{name:string;dtype?:string;missing?:number}[]};node_level_validation?:boolean;rules_evaluated?:boolean;
 comparisons?:{dataset_id:string;version_id?:string;row_delta?:number;row_ratio?:number|null;added_columns?:string[];removed_columns?:string[];columns?:{name:string;before_type?:string;after_type?:string;missing_delta?:number|null}[]}[];
};
export type SourceSchemaChange = {
 detected_at:string;job_id?:string;base_version_id?:string;candidate_version_id?:string;policy:'strict';
 diff:{added:{name:string;dtype:string}[];removed:{name:string;dtype:string}[];type_changed:{name:string;before:string;after:string}[];order_changed:boolean};
};
export type SchemaChangeImpact = {
 source_id:string;current_version_id:string|null;schema_change:SourceSchemaChange|null;
 impact:{datasets:{id:string;name:string;direct:boolean;behavior:string}[];dashboards:{id:string;name:string;widget_ids:string[];widget_count:number;behavior:string}[];scope?:string;excluded?:unknown;permission_filtered?:boolean};
 policy?:unknown;recovery?:unknown;
};
