<script lang="ts">
  import type { Category } from "../types";
  import { t } from "../i18n";
  import { RAIL_SECTIONS } from "../heroes";

  export let categories: Category[] = [];
  export let selectedCategory: string = "";
  export let isLoadingCategories: boolean = false;
  export let onSelectCategory: (cat: Category) => void;

  let searchQuery = "";

  $: filteredCategories = categories.filter((c) => c.name.toLowerCase().includes(searchQuery.toLowerCase()));

  interface Section {
    id: string;
    nameKey: string;
    items: Category[];
  }

  // Group the known categories into sections; unknown categories trail in the last ("other") section.
  $: sections = (() => {
    const byId = new Map(filteredCategories.map((c) => [c.id, c]));
    const used = new Set<string>();
    const out: Section[] = [];
    for (const section of RAIL_SECTIONS) {
      const items: Category[] = [];
      for (const id of section.ids) {
        const cat = byId.get(id);
        if (cat) {
          items.push(cat);
          used.add(id);
        }
      }
      if (section.id === "other") {
        for (const cat of filteredCategories) {
          if (!used.has(cat.id)) items.push(cat);
        }
      }
      if (items.length > 0) out.push({ id: section.id, nameKey: section.nameKey, items });
    }
    return out;
  })();
</script>

<aside class="sidebar">
  <div class="sidebar-search">
    <input type="text" placeholder={$t("placeholder_search_categories")} bind:value={searchQuery} />
  </div>
  <div class="category-list">
    {#if isLoadingCategories}
      <div class="loading-item">{$t("label_loading_categories")}</div>
    {:else}
      {#each sections as section (section.id)}
        <div class="section-title">{$t(section.nameKey)}</div>
        {#each section.items as cat (cat.id)}
          <button
            class="category-item {selectedCategory === cat.id ? 'active' : ''}"
            on:click={() => onSelectCategory(cat)}
          >
            {cat.name}
          </button>
        {/each}
      {/each}
      {#if sections.length === 0}
        <div class="loading-item">{$t("label_no_categories")}</div>
      {/if}
    {/if}
  </div>
</aside>

<style>
  .sidebar {
    width: 180px;
    border-right: 1px solid var(--border-color, #000);
    display: flex;
    flex-direction: column;
    background: var(--bg-primary, #fff);
    color: var(--text-primary, #000);
    flex-shrink: 0;
  }

  .sidebar-search {
    height: 38px;
    padding: 0 8px;
    border-bottom: 1px solid var(--border-color, #000);
    display: flex;
    align-items: center;
    box-sizing: border-box;
  }

  .sidebar-search input {
    width: 100%;
    height: 24px;
    padding: 0 6px;
    border: 1px solid var(--input-border, #000);
    background: var(--input-bg, #fff);
    color: var(--input-text, #000);
    font-size: 12px;
    outline: none;
    box-sizing: border-box;
  }

  .sidebar-search input:focus {
    outline: 1px solid var(--accent);
  }

  .category-list {
    flex: 1;
    overflow-y: auto;
  }

  .section-title {
    padding: 8px 8px 3px;
    font-size: 10px;
    font-weight: 800;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    color: var(--text-secondary, #777);
    border-bottom: 1px solid var(--border-color, #eee);
    background: var(--bg-secondary, rgba(0, 0, 0, 0.04));
    position: sticky;
    top: 0;
    z-index: 1;
  }

  .loading-item {
    padding: 8px;
    font-size: 11px;
    color: var(--text-secondary, #666);
  }

  .category-item {
    width: 100%;
    padding: 6px 8px 6px 14px;
    text-align: left;
    border: none;
    border-bottom: 1px solid var(--border-color, #eee);
    background: var(--bg-primary, #fff);
    color: var(--text-primary, #000);
    cursor: pointer;
    font-size: 12px;
  }

  .category-item:hover,
  .category-item.active {
    background: var(--accent, #ffd55e);
    color: var(--accent-text, #000);
  }
</style>
