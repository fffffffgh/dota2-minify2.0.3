export interface Category {
  id: string;
  name: string;
  description: string;
}

export interface D2Mod {
  name: string;
  label?: string;
  author?: string | string[];
  sender?: string | string[];
  tags?: string[] | Record<string, boolean>;
  preview_url?: string | null;
  file?: string;
  links?: any[];
  /** Group the mod came from in grouped categories (hero-items, item-effects, creeps, ...). */
  _group?: string | null;
  _groupId?: string | null;
  [key: string]: any;
}

export interface HeroAsset {
  name: string;
  /** data URI of the portrait */
  image: string;
  key: string;
  folder?: string;
}

export interface InstalledMod {
  name: string;
  category: string;
  label?: string;
  folder: string;
  enabled?: boolean;
  source_date?: number | string | null;
}
