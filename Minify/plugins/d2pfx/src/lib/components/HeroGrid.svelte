<script lang="ts">
  import { ATTRIBUTE_ORDER, attrOfKey, heroKey, type HeroColumn } from "../heroes";
  import { t } from "../i18n";

  export let heroes: string[] = [];
  /** letters-only key -> number of (currently loaded, settings-filtered) mods */
  export let counts: Record<string, number> = {};
  /** letters-only key -> true when at least one of the hero's mods is installed */
  export let installed: Record<string, boolean> = {};
  /** letters-only key -> { name, image (data URI) } from the user's hero assets folder */
  export let assets: Record<string, { name: string; image: string }> = {};

  import { createEventDispatcher } from "svelte";
  const dispatch = createEventDispatcher<{ pick: string }>();

  const COLUMNS: Array<{ id: HeroColumn; labelKey: string; dot: string }> = [
    { id: "str", labelKey: "col_str", dot: "#e0342b" },
    { id: "agi", labelKey: "col_agi", dot: "#38c150" },
    { id: "int", labelKey: "col_int", dot: "#2aa4e0" },
    { id: "all", labelKey: "col_all", dot: "#b468e0" },
  ];

  $: groups = COLUMNS.map((col) => ({
    ...col,
    members: heroes.filter((h) => attrOfKey(heroKey(h)) === col.id).sort((a, b) => a.localeCompare(b)),
  })).filter((g) => g.members.length > 0);

  // heroes whose attribute is unknown (new heroes not in the static table) still need a home
  $: others = heroes.filter((h) => attrOfKey(heroKey(h)) === "other").sort((a, b) => a.localeCompare(b));
</script>

<div class="hero-grid">
  {#each groups as group}
    <section class="hero-column" data-attr={group.id}>
      <h2 class="col-title">
        <span class="dot" style="background: {group.dot}"></span>
        {$t(group.labelKey)}
        <span class="col-count">{group.members.length}</span>
      </h2>
      <div class="tiles">
        {#each group.members as hero (hero)}
          {@const key = heroKey(hero)}
          {@const art = assets[key]}
          <button
            type="button"
            class="tile {installed[key] ? 'installed' : ''}"
            title={hero}
            aria-label={hero}
            on:click={() => dispatch("pick", hero)}
          >
            {#if art?.image}
              <img src={art.image} alt="" loading="lazy" decoding="async" />
            {:else}
              <span class="tile-fallback" aria-hidden="true">{hero.slice(0, 2).toUpperCase()}</span>
            {/if}
            {#if installed[key]}
              <span class="tile-installed" aria-hidden="true">&#10003;</span>
            {/if}
            {#if counts[key]}
              <span class="tile-count">{counts[key]}</span>
            {/if}
            <span class="tile-name">{hero}</span>
          </button>
        {/each}
      </div>
    </section>
  {/each}
  {#if others.length > 0}
    <section class="hero-column" data-attr="other">
      <h2 class="col-title">
        <span class="dot" style="background: #8a8a8a"></span>
        {$t("col_other")}
        <span class="col-count">{others.length}</span>
      </h2>
      <div class="tiles">
        {#each others as hero (hero)}
          {@const key = heroKey(hero)}
          {@const art = assets[key]}
          <button
            type="button"
            class="tile {installed[key] ? 'installed' : ''}"
            title={hero}
            aria-label={hero}
            on:click={() => dispatch("pick", hero)}
          >
            {#if art?.image}
              <img src={art.image} alt="" loading="lazy" decoding="async" />
            {:else}
              <span class="tile-fallback" aria-hidden="true">{hero.slice(0, 2).toUpperCase()}</span>
            {/if}
            {#if installed[key]}
              <span class="tile-installed" aria-hidden="true">&#10003;</span>
            {/if}
            {#if counts[key]}
              <span class="tile-count">{counts[key]}</span>
            {/if}
            <span class="tile-name">{hero}</span>
          </button>
        {/each}
      </div>
    </section>
  {/if}
</div>

<style>
  .hero-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
    gap: 14px;
    align-items: start;
  }

  .col-title {
    display: flex;
    align-items: center;
    gap: 8px;
    margin: 2px 0 8px;
    font-size: 14px;
    font-weight: 700;
    color: var(--text-primary, #000);
  }

  .dot {
    width: 12px;
    height: 12px;
    border-radius: 50%;
    display: inline-block;
  }

  .col-count {
    font-size: 11px;
    font-weight: 600;
    color: var(--text-secondary, #666);
  }

  .tiles {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(72px, 1fr));
    gap: 6px;
  }

  .tile {
    position: relative;
    aspect-ratio: 3 / 4;
    border: 1px solid var(--border-color, #222);
    border-radius: 4px;
    overflow: hidden;
    background: #16161d;
    cursor: pointer;
    padding: 0;
    display: block;
  }

  .tile img {
    position: absolute;
    inset: 0;
    width: 100%;
    height: 100%;
    object-fit: cover;
    object-position: 50% 12%;
    transition:
      filter 0.15s ease,
      transform 0.15s ease;
  }

  .tile:hover img,
  .tile:focus-visible img {
    filter: brightness(1.12);
    transform: scale(1.04);
  }

  .tile:hover,
  .tile:focus-visible {
    border-color: var(--accent, #ffd55e);
    outline: 1px solid var(--accent, #ffd55e);
  }

  .tile-fallback {
    position: absolute;
    inset: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 26px;
    font-weight: 800;
    letter-spacing: 1px;
    color: var(--accent, #ffd55e);
    background: radial-gradient(circle at 50% 30%, #23232e 0%, #14141a 75%);
  }

  .tile-installed {
    position: absolute;
    top: 3px;
    right: 4px;
    font-size: 13px;
    line-height: 1;
    color: #fff;
    background: rgba(56, 193, 80, 0.85);
    border-radius: 50%;
    width: 18px;
    height: 18px;
    display: flex;
    align-items: center;
    justify-content: center;
  }

  .tile-count {
    position: absolute;
    top: 3px;
    left: 4px;
    font-size: 10px;
    font-weight: 700;
    line-height: 1;
    color: #0e0e12;
    background: var(--accent, #ffd55e);
    border-radius: 8px;
    padding: 3px 5px;
  }

  .tile-name {
    position: absolute;
    left: 0;
    right: 0;
    bottom: 0;
    padding: 14px 4px 4px;
    font-size: 10px;
    font-weight: 700;
    line-height: 1.25;
    text-align: center;
    color: #fff;
    background: linear-gradient(to top, rgba(0, 0, 0, 0.82), rgba(0, 0, 0, 0));
    text-shadow: 0 1px 2px rgba(0, 0, 0, 0.8);
    pointer-events: none;
    opacity: 0;
    transform: translateY(3px);
    transition:
      opacity 0.15s ease,
      transform 0.15s ease;
  }

  /* hover/focus reveals the name overlay; always visible on initials-only fallback tiles */
  .tile:hover .tile-name,
  .tile:focus-visible .tile-name,
  .tile-fallback ~ .tile-name {
    opacity: 1;
    transform: none;
  }
</style>
