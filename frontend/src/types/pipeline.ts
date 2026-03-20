export type PipelineListItem = {
  pipeline_id: string;
  name: string;
  abbreviation: string;
  version: string;
  category: string;
  is_active: boolean;
  license_balance: number;
  created_at: string;
};

export type PipelineLicenseBalance = {
  pipeline_id: string;
  balance: number;
  total_granted: number;
  total_consumed: number;
};

export type PipelineCardItem = PipelineListItem & {
  icon_url: string;
  license: PipelineLicenseBalance;
};

export type PipelineImportResponse = {
  pipeline_id: string;
  name: string;
  abbreviation: string;
  version: string;
};

export type LicenseImportResponse = {
  detail: string;
  pipeline_id: string;
  lic_id: string;
  amount: number;
  balance: number;
};

export type PipelineTopUpPayload = {
  message?: string;
};

export type PipelineTopUpResponse = {
  detail: string;
};
