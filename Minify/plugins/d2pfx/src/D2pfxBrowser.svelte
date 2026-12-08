<script lang="ts">
  import { onMount } from "svelte";
  import type { Category, D2Mod, InstalledMod } from "./lib/types";
  import { callApi, getApi, getModKey, isInstalled, notifyParentModsRefreshed, setModState } from "./lib/api";
  import Sidebar from "./lib/components/Sidebar.svelte";
  import Header from "./lib/components/Header.svelte";
  import ModCard from "./lib/components/ModCard.svelte";
  import HeroGrid from "./lib/components/HeroGrid.svelte";
  import { STATIC_HERO_NAMES, heroKey, heroOf } from "./lib/heroes";
  import { t, setPluginLocale } from "./lib/i18n";

  let categories: Category[] = [];
  let selectedCategory: string = "";
  let selectedCatName: string = "";
  let selectedCatDesc: string = "";

  let mods: D2Mod[] = [];
  let installedMods: InstalledMod[] = [];
  let modSearchQuery = "";

  let isLoadingCategories = false;
  let isLoadingMods = false;
  let installingMap: Record<string, boolean> = {};
  let updatingMap: Record<string, boolean> = {};
  let enabledMap: Record<string, boolean> = {};
  let actionMessage = "";
  let previewModal: { url: string; title: string } | null = null;

  // --- hero grid state ---
  type HeroView = "grid" | "list";
  const HERO_VIEW_KEY = "d2pfx.heroView";
  let catalogHeroes: string[] = [];
  let heroAssets: Record<string, { name: string; image: string }> = {};
  let heroAssetsLoaded = false;
  let viewMode: HeroView = loadHeroView();
  let selectedHero: string | null = null;
  let activeChips: string[] = [];

  function loadHeroView(): HeroView {
    try {
      return localStorage.getItem(HERO_VIEW_KEY) === "list" ? "list" : "grid";
    } catch (_) {
      return "grid";
    }
  }

  function setViewMode(next: HeroView) {
    viewMode = next;
    try {
      localStorage.setItem(HERO_VIEW_KEY, next);
    } catch (_) {}
  }

  const heroList = () => (catalogHeroes.length ? catalogHeroes : STATIC_HERO_NAMES);
  const CHIPS: Array<[string, string]> = [
    ["effects", "chip_effects"],
    ["icons", "chip_icons"],
    ["anime", "chip_anime"],
    ["adult", "chip_adult"],
  ];

  function openPreview(url: string, title: string) {
    previewModal = { url, title };
  }

  function closePreview() {
    previewModal = null;
  }

  async function loadCategories() {
    isLoadingCategories = true;
    try {
      const res = await callApi("get_categories");
      categories = Array.isArray(res) ? res : [];
      if (categories.length > 0 && !selectedCategory) {
        await selectCategory(categories[0]);
      }
    } catch (err) {
      console.error("Error loading D2PFX categories:", err);
      actionMessage = `Error loading categories: ${err}`;
      categories = [];
    } finally {
      isLoadingCategories = false;
    }
  }

  async function refreshInstalledMods() {
    try {
      const res = await callApi("get_installed_mods");
      installedMods = Array.isArray(res) ? res : [];
      const updated: Record<string, boolean> = { ...enabledMap };
      for (const inst of installedMods) {
        const key = `${inst.category}::${inst.name}::${inst.label || ""}`;
        if (inst.enabled !== undefined) {
          updated[key] = Boolean(inst.enabled);
        }
      }
      enabledMap = updated;
    } catch (err) {
      console.error("Error loading installed D2PFX mods:", err);
      installedMods = [];
    }
  }

  async function selectCategory(cat: Category) {
    selectedCategory = cat.id;
    selectedCatName = cat.name;
    selectedCatDesc = cat.description;
    selectedHero = null;
    activeChips = [];
    if (cat.id === "heroes" && !heroAssetsLoaded) {
      loadHeroAssets();
    }
    await Promise.all([fetchMods(), refreshInstalledMods()]);
  }

  async function loadCatalogMeta() {
    try {
      const res = await callApi("get_catalog_meta");
      if (res && Array.isArray(res.heroes) && res.heroes.length > 0) {
        catalogHeroes = res.heroes.map(String);
      }
    } catch (err) {
      console.error("Could not load catalog meta (hero list):", err);
    }
  }

  async function loadHeroAssets() {
    try {
      heroAssetsLoaded = true;
      const res = await callApi("get_hero_assets");
      if (res && res.assets && typeof res.assets === "object") {
        const mapped: Record<string, { name: string; image: string }> = {};
        for (const [key, asset] of Object.entries<any>(res.assets)) {
          if (asset && asset.image) {
            mapped[key] = { name: String(asset.name || key), image: String(asset.image) };
          }
        }
        heroAssets = mapped;
      }
    } catch (err) {
      console.error("Could not load hero assets:", err);
    }
  }

  async function fetchMods() {
    if (!selectedCategory) return;
    isLoadingMods = true;
    try {
      const res = await callApi("get_mods", {
        cat_id: selectedCategory,
        search: modSearchQuery,
        include_nsfw: activeChips.includes("adult"),
        include_anime: activeChips.includes("anime"),
      });
      mods = Array.isArray(res) ? res : [];
    } catch (err) {
      console.error("Error fetching D2PFX mods:", err);
      mods = [];
    } finally {
      isLoadingMods = false;
    }
  }

  function handleSearchChange(query: string) {
    modSearchQuery = query;
    fetchMods();
  }

  function modHasTag(m: D2Mod, tag: string): boolean {
    const tags: any = m.tags;
    if (!tags) return false;
    if (Array.isArray(tags)) return tags.some((t) => String(t).toLowerCase() === tag);
    if (typeof tags === "object") return Boolean(tags[tag]);
    return false;
  }

  function toggleChip(tag: string) {
    activeChips = activeChips.includes(tag) ? activeChips.filter((c) => c !== tag) : [...activeChips, tag];
    if (tag === "adult" || tag === "anime") {
      // NSFW/anime mods are hidden by default on the backend; an explicit chip click opts in.
      fetchMods();
    }
  }

  function pickHero(e: CustomEvent<string>) {
    selectedHero = e.detail;
    activeChips = [];
  }

  function clearSelectedHero() {
    selectedHero = null;
    activeChips = [];
  }

  function hasNewerVersion(mod: D2Mod): boolean {
    const installed = installedMods.find(
      (item) =>
        item.name === mod.name && item.category === selectedCategory && (item.label || "") === (mod.label || ""),
    );
    if (!installed) return false;

    const latestDate = parseModDate(mod.meta?.date);
    if (latestDate === null) return false;
    const installedDate = parseModDate(installed.source_date);
    return installedDate === null || latestDate > installedDate;
  }

  function parseModDate(value: unknown): number | null {
    if (typeof value === "number" && Number.isFinite(value)) return value;
    if (typeof value !== "string" || !value) return null;
    const numeric = Number(value);
    if (Number.isFinite(numeric)) return numeric;
    const parsed = Date.parse(value);
    return Number.isNaN(parsed) ? null : parsed;
  }

  async function handleInstall(m: D2Mod) {
    const key = getModKey(m, selectedCategory);
    installingMap = { ...installingMap, [key]: true };
    enabledMap = { ...enabledMap, [key]: true };
    actionMessage = `Installing ${m.name}...`;

    try {
      await setModState(m.name, selectedCategory, m.label, true);
      notifyParentModsRefreshed();
    } catch (err) {
      console.error("Error setting mod initial state in mods.json:", err);
    }

    try {
      const res = await callApi("install_mod", {
        mod: m,
        cat_id: selectedCategory,
      });
      if (res?.success) {
        await refreshInstalledMods();
        notifyParentModsRefreshed();
        actionMessage = `Successfully installed ${m.name}`;
      } else {
        actionMessage = `Failed: ${res?.error || "Unknown error"}`;
      }
    } catch (err) {
      actionMessage = `Install error: ${err}`;
    } finally {
      const copy = { ...installingMap };
      delete copy[key];
      installingMap = copy;
      setTimeout(() => (actionMessage = ""), 4000);
    }
  }

  async function handleUpdate(m: D2Mod) {
    const key = getModKey(m, selectedCategory);
    installingMap = { ...installingMap, [key]: true };
    updatingMap = { ...updatingMap, [key]: true };
    actionMessage = `Updating ${m.name}...`;
    try {
      const res = await callApi("update_mod", {
        mod: m,
        cat_id: selectedCategory,
      });
      if (res?.success) {
        await Promise.all([fetchMods(), refreshInstalledMods()]);
        notifyParentModsRefreshed();
        actionMessage = `Successfully updated ${m.name}`;
      } else {
        actionMessage = `Failed: ${res?.error || "Unknown error"}`;
      }
    } catch (err) {
      actionMessage = `Update error: ${err}`;
    } finally {
      const copy = { ...installingMap };
      delete copy[key];
      installingMap = copy;
      const updatingCopy = { ...updatingMap };
      delete updatingCopy[key];
      updatingMap = updatingCopy;
      setTimeout(() => (actionMessage = ""), 4000);
    }
  }

  async function handleToggleEnabled(m: D2Mod, nextEnabled: boolean) {
    const key = getModKey(m, selectedCategory);
    enabledMap = { ...enabledMap, [key]: nextEnabled };
    try {
      await setModState(m.name, selectedCategory, m.label, nextEnabled);
      notifyParentModsRefreshed();
    } catch (err) {
      console.error("Error toggling mod state in mods.json:", err);
    }
  }

  async function handleUninstall(m: D2Mod) {
    const key = getModKey(m, selectedCategory);
    installingMap = { ...installingMap, [key]: true };
    actionMessage = `Removing ${m.name}...`;
    try {
      const res = await callApi("uninstall_mod", {
        mod_name: m.name,
        cat_id: selectedCategory,
        label: m.label,
      });
      if (res?.success) {
        const copyEnabled = { ...enabledMap };
        delete copyEnabled[key];
        enabledMap = copyEnabled;
        await refreshInstalledMods();
        notifyParentModsRefreshed();
        actionMessage = `Successfully removed ${m.name}`;
      } else {
        actionMessage = `Failed: ${res?.error || "Unknown error"}`;
      }
    } catch (err) {
      actionMessage = `Remove error: ${err}`;
    } finally {
      const copy = { ...installingMap };
      delete copy[key];
      installingMap = copy;
      setTimeout(() => (actionMessage = ""), 4000);
    }
  }

  async function handlePruneMetadata() {
    actionMessage = "Refreshing metadata cache...";
    try {
      await callApi("prune_metadata_cache");
      await loadCategories();
      if (selectedCategory) await fetchMods();
      actionMessage = "Metadata cache refreshed.";
    } catch (err) {
      actionMessage = `Prune error: ${err}`;
    } finally {
      setTimeout(() => (actionMessage = ""), 3000);
    }
  }

  // --- derived hero grid views ---
  interface ModSection {
    title: string | null;
    mods: D2Mod[];
  }

  $: isHeroesCategory = selectedCategory === "heroes";
  $: heroFilteredMods = (() => {
    let list = mods;
    if (selectedHero) list = list.filter((m) => heroOf(m.name, heroList()) === selectedHero);
    if (activeChips.length) list = list.filter((m) => activeChips.every((c) => modHasTag(m, c)));
    return list;
  })();
  $: displayMods = (() => {
    if (isHeroesCategory && !modSearchQuery.trim()) {
      return [...heroFilteredMods].sort((a, b) => a.name.localeCompare(b.name));
    }
    return heroFilteredMods;
  })();
  $: heroCounts = (() => {
    const counts: Record<string, number> = {};
    for (const m of mods) {
      const h = heroOf(m.name, heroList());
      if (h) {
        const k = heroKey(h);
        counts[k] = (counts[k] || 0) + 1;
      }
    }
    return counts;
  })();
  $: installedHeroKeys = (() => {
    const keys: Record<string, boolean> = {};
    for (const inst of installedMods) {
      const h = heroOf(inst.name, heroList());
      if (h) keys[heroKey(h)] = true;
    }
    return keys;
  })();
  $: sections = buildSections(displayMods);
  $: showHeroGrid = isHeroesCategory && viewMode === "grid" && !selectedHero;

  function buildSections(list: D2Mod[]): ModSection[] {
    // Grouped catalog categories carry _group; the flat "heroes" list is grouped by the hero parsed from each mod's name,
    // so the list view reads "Alchemist / Bane / Batrider ..." just like the catalog's hero-items page.
    const catalogGrouping = list.some((m) => m._group) && !modSearchQuery.trim();
    const heroGrouping =
      !catalogGrouping &&
      isHeroesCategory &&
      !selectedHero &&
      !modSearchQuery.trim() &&
      list.some((m) => heroOf(m.name, heroList()));
    if (!catalogGrouping && !heroGrouping) return [{ title: null, mods: list }];
    const groupOf = (m: D2Mod): string | null =>
      catalogGrouping ? (m._group ?? null) : heroOf(m.name, heroList()) || null;
    const map = new Map<string | null, D2Mod[]>();
    for (const m of list) {
      const t = groupOf(m);
      const arr = map.get(t) ?? [];
      arr.push(m);
      map.set(t, arr);
    }
    const titled = [...map.entries()].filter(([k]) => k !== null);
    titled.sort((a, b) => String(a[0]).localeCompare(String(b[0])));
    const out: ModSection[] = titled.map(([title, items]) => ({ title: title as string, mods: items }));
    const rest = map.get(null);
    if (rest && rest.length) out.push({ title: null, mods: rest });
    return out;
  }

  onMount(() => {
    const handleParentMessage = (e: MessageEvent) => {
      if (e.data?.type === "MODS_UPDATED" || e.data?.type === "TAB_ACTIVE" || e.data?.type === "REFRESH_MODS") {
        refreshInstalledMods();
      } else if (e.data?.type === "LOCALE_CHANGED" && e.data.lang) {
        setPluginLocale(e.data.lang, e.data.dict);
      }
    };

    try {
      const parentApi = (window.parent as any)?.pywebview?.api;
      if (parentApi?.get_current_locale) {
        Promise.all([parentApi.get_current_locale(), parentApi.get_localization ? parentApi.get_localization() : null])
          .then(([lang, dict]) => {
            if (lang) setPluginLocale(lang, dict || {});
          })
          .catch(() => {});
      }
    } catch (_) {}

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape" && previewModal) {
        e.preventDefault();
        e.stopPropagation();
        closePreview();
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    window.addEventListener("message", handleParentMessage);
    window.addEventListener("focus", refreshInstalledMods);

    const handleVisibility = () => {
      if (!document.hidden) {
        refreshInstalledMods();
      }
    };
    document.addEventListener("visibilitychange", handleVisibility);

    const init = async () => {
      if (getApi()) {
        await loadCategories();
        await refreshInstalledMods();
        loadCatalogMeta();
        if (selectedCategory === "heroes") await loadHeroAssets();
      } else {
        setTimeout(init, 100);
      }
    };
    init();

    return () => {
      window.removeEventListener("keydown", handleKeyDown);
      window.removeEventListener("message", handleParentMessage);
      window.removeEventListener("focus", refreshInstalledMods);
      document.removeEventListener("visibilitychange", handleVisibility);
    };
  });
</script>

<div class="d2pfx-container">
  <Sidebar {categories} {selectedCategory} {isLoadingCategories} onSelectCategory={selectCategory} />

  <main class="main-pane">
    <Header
      categoryName={selectedCatName}
      categoryDesc={selectedCatDesc}
      searchQuery={modSearchQuery}
      onSearchChange={handleSearchChange}
      onRefreshData={handlePruneMetadata}
    />

    <div class="mods-grid-container">
      {#if isHeroesCategory}
        <div class="hero-toolbar">
          <div class="view-toggle" role="group" aria-label={$t("label_view_toggle")}>
            <button
              type="button"
              class="view-btn {viewMode === 'grid' ? 'active' : ''}"
              on:click={() => setViewMode("grid")}>{$t("toggle_grid")}</button
            >
            <button
              type="button"
              class="view-btn {viewMode === 'list' ? 'active' : ''}"
              on:click={() => setViewMode("list")}>{$t("toggle_list")}</button
            >
          </div>
        </div>
      {/if}

      {#if isLoadingMods}
        <div class="loading-grid">{$t("label_loading_mods")}</div>
      {:else if showHeroGrid}
        <HeroGrid
          heroes={heroList()}
          counts={heroCounts}
          installed={installedHeroKeys}
          assets={heroAssets}
          on:pick={pickHero}
        />
      {:else}
        {#if selectedHero}
          <div class="hero-filter-row">
            <button type="button" class="back-btn" on:click={clearSelectedHero}>{$t("heroes_back")}</button>
            <span class="hero-filter-name">{selectedHero}</span>
            <span class="hero-filter-count">{displayMods.length}</span>
          </div>
        {/if}
        {#if isHeroesCategory}
          <div class="chips">
            {#each CHIPS as [tag, key]}
              <button
                type="button"
                class="chip {activeChips.includes(tag) ? 'active' : ''}"
                on:click={() => toggleChip(tag)}>{$t(key)}</button
              >
            {/each}
          </div>
        {/if}
        {#if displayMods.length === 0}
          <div class="empty-grid">{$t("label_no_mods_found")}</div>
        {:else}
          {#each sections as section (section.title ?? "__flat__")}
            {#if section.title}
              <h3 class="group-heading">{section.title}</h3>
            {/if}
            <div class="mods-grid">
              {#each section.mods as m}
                {@const key = getModKey(m, selectedCategory)}
                <ModCard
                  mod={m}
                  installed={isInstalled(m, selectedCategory, installedMods)}
                  inProgress={Boolean(installingMap[key])}
                  updating={Boolean(updatingMap[key])}
                  updateAvailable={hasNewerVersion(m)}
                  enabled={Boolean(enabledMap[key])}
                  onInstall={handleInstall}
                  onUpdate={handleUpdate}
                  onUninstall={handleUninstall}
                  onToggleEnabled={handleToggleEnabled}
                  onPreview={openPreview}
                />
              {/each}
            </div>
          {/each}
        {/if}
      {/if}
    </div>
  </main>

  {#if previewModal}
    <div
      class="lightbox-backdrop"
      on:click|stopPropagation={closePreview}
      role="button"
      tabindex="-1"
      on:keydown={(e) => {
        if (e.key === "Escape") {
          e.stopPropagation();
          e.preventDefault();
          closePreview();
        }
      }}
    >
      <!-- svelte-ignore a11y-no-noninteractive-element-interactions -->
      <!-- svelte-ignore a11y-click-events-have-key-events -->
      <div class="lightbox-card" on:click|stopPropagation role="dialog" aria-modal="true" aria-label="Image Preview">
        <header class="lightbox-header">
          <span class="lightbox-title">{previewModal.title} - {$t("label_preview")}</span>
          <button
            class="close-btn"
            type="button"
            on:click|stopPropagation={closePreview}
            aria-label={$t("button_close")}
          >
            &times;
          </button>
        </header>
        <div
          class="lightbox-body"
          role="button"
          tabindex="-1"
          on:click|stopPropagation={closePreview}
          on:keydown={(e) => {
            if (e.key === "Enter" || e.key === " " || e.key === "Escape") {
              e.stopPropagation();
              e.preventDefault();
              closePreview();
            }
          }}
          title={$t("title_click_to_close")}
        >
          <img src={previewModal.url} alt={previewModal.title} />
        </div>
      </div>
    </div>
  {/if}
</div>

<style>
  .d2pfx-container {
    display: flex;
    height: 100vh;
    width: 100vw;
    margin: 0;
    padding: 0;
    background: var(--bg-primary, #fff);
    color: var(--text-primary, #000);
    font-family: "Inter", system-ui, -apple-system, "Segoe UI", Arial, sans-serif;
    font-size: 13px;
  }

  .main-pane {
    flex: 1;
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }

  .mods-grid-container {
    flex: 1;
    padding: 10px;
    overflow-y: auto;
  }

  .loading-grid,
  .empty-grid {
    padding: 16px;
    font-size: 12px;
    color: var(--text-secondary, #666);
  }

  .mods-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(170px, 1fr));
    gap: 10px;
  }

  .hero-toolbar {
    display: flex;
    align-items: center;
    justify-content: flex-end;
    margin-bottom: 10px;
  }

  .view-toggle {
    display: inline-flex;
    border: 1px solid var(--border-color, #000);
    border-radius: 6px;
    overflow: hidden;
  }

  .view-btn {
    padding: 5px 12px;
    font-size: 12px;
    font-weight: 600;
    border: none;
    background: var(--bg-primary, #fff);
    color: var(--text-primary, #000);
    cursor: pointer;
  }

  .view-btn.active {
    background: var(--accent, #ffd55e);
    color: var(--accent-text, #000);
  }

  .hero-filter-row {
    display: flex;
    align-items: center;
    gap: 10px;
    margin: 2px 0 8px;
  }

  .back-btn {
    padding: 4px 10px;
    font-size: 12px;
    font-weight: 700;
    border: 1px solid var(--border-color, #000);
    border-radius: 6px;
    background: var(--bg-primary, #fff);
    color: var(--text-primary, #000);
    cursor: pointer;
  }

  .back-btn:hover {
    background: var(--accent, #ffd55e);
    color: var(--accent-text, #000);
  }

  .hero-filter-name {
    font-size: 16px;
    font-weight: 800;
    color: var(--text-primary, #000);
  }

  .hero-filter-count {
    font-size: 11px;
    font-weight: 700;
    color: var(--text-secondary, #666);
    border: 1px solid var(--border-color, #000);
    border-radius: 10px;
    padding: 2px 8px;
  }

  .chips {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin: 0 0 10px;
  }

  .chip {
    padding: 4px 12px;
    font-size: 12px;
    font-weight: 600;
    border: 1px solid var(--border-color, #000);
    border-radius: 14px;
    background: var(--bg-primary, #fff);
    color: var(--text-primary, #000);
    cursor: pointer;
  }

  .chip.active {
    background: var(--accent, #ffd55e);
    color: var(--accent-text, #000);
    border-color: var(--accent, #ffd55e);
  }

  .group-heading {
    margin: 18px 2px 8px;
    padding-bottom: 4px;
    font-size: 14px;
    font-weight: 800;
    color: var(--accent, #8e6bf0);
    border-bottom: 1px solid var(--border-color, #eee);
    letter-spacing: 0.02em;
  }

  .group-heading:first-of-type {
    margin-top: 2px;
  }

  .lightbox-backdrop {
    position: fixed;
    inset: 0;
    background: rgba(0, 0, 0, 0.85);
    z-index: 2000;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 20px;
  }

  .lightbox-card {
    background: var(--modal-bg, #fff);
    border: 1px solid var(--modal-border, #000);
    display: flex;
    flex-direction: column;
    max-width: 92vw;
    max-height: 92vh;
    box-sizing: border-box;
  }

  .lightbox-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    height: 38px;
    padding: 6px 12px;
    border-bottom: 1px solid var(--border-color, #000);
    background: var(--modal-bg, #fff);
    gap: 12px;
    box-sizing: border-box;
  }

  .lightbox-title {
    font-size: 13px;
    font-weight: bold;
    color: var(--text-primary, #000);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .close-btn {
    background: var(--btn-bg, #fff);
    color: var(--btn-text, #000);
    border: 1px solid var(--btn-border, #000);
    padding: 2px 8px;
    cursor: pointer;
  }

  .close-btn:hover {
    background: var(--btn-hover-bg, #f0f0f0);
    border-color: var(--btn-hover-border, var(--border-color, #000));
  }

  .close-btn:active {
    background: var(--btn-active-bg, #000);
    color: var(--btn-active-text, #fff);
  }

  .lightbox-body {
    display: flex;
    align-items: center;
    justify-content: center;
    overflow: hidden;
    padding: 12px;
    background: var(--terminal-bg, var(--bg-primary, #000));
    cursor: zoom-out;
  }

  .lightbox-body img {
    max-width: 88vw;
    max-height: 80vh;
    object-fit: contain;
    display: block;
  }
</style>
