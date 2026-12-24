const rowsElement = document.querySelector("#market-rows");
const searchInput = document.querySelector("#search");
const marketError = document.querySelector("#market-error");
const chartError = document.querySelector("#chart-error");
const analysisError = document.querySelector("#analysis-error");
const updatedElement = document.querySelector("#last-updated");
const chartTitle = document.querySelector("#chart-title");
const intervalLabels = { "1h": "ساعتی", "4h": "چهارساعته", "1d": "روزانه", "1w": "هفتگی" };
let selectedSymbol = "BTCUSDT";
let selectedInterval = "1d";
let currentMarkets = [];
let currentView = "all";
let sortKey = "quoteVolume";
let sortDirection = -1;
let chart;
const favorites = loadFavorites();

const numberFormat = new Intl.NumberFormat("en-US", { maximumFractionDigits: 8 });
const compactFormat = new Intl.NumberFormat("en-US", { notation: "compact", maximumFractionDigits: 2 });
const names = {
  BTC: "بیت‌کوین", ETH: "اتریوم", BNB: "بایننس‌کوین", SOL: "سولانا",
  XRP: "ریپل", ADA: "کاردانو", DOGE: "دوج‌کوین", AVAX: "آوالانچ",
  LINK: "چین‌لینک", DOT: "پولکادات", TRX: "ترون", LTC: "لایت‌کوین"
};

function loadFavorites() {
  try {
    const stored = JSON.parse(localStorage.getItem("nabz-favorites") || "[]");
    if (!Array.isArray(stored)) throw new TypeError("Favorite data is not an array");
    return new Set(stored.filter(symbol => typeof symbol === "string"));
  } catch (error) {
    console.warn("Could not read saved favorites:", error);
    return new Set();
  }
}

function saveFavorites() {
  try {
    localStorage.setItem("nabz-favorites", JSON.stringify([...favorites]));
  } catch (error) {
    console.warn("Could not save favorites:", error);
    showError(marketError, "ذخیرهٔ علاقه‌مندی‌ها در این مرورگر ممکن نیست.");
  }
}

function showError(element, message) {
  element.textContent = message;
  element.hidden = false;
}

function clearError(element) {
  element.hidden = true;
  element.textContent = "";
}

function makeCell(className, text) {
  const cell = document.createElement("td");
  cell.className = className;
  cell.textContent = text;
  return cell;
}

function renderMarkets(markets) {
  rowsElement.replaceChildren();
  if (!markets.length) {
    const row = document.createElement("tr");
    const message = currentView === "favorites" && !favorites.size
      ? "هنوز رمزارزی به علاقه‌مندی‌ها اضافه نکرده‌اید؛ روی ستارهٔ کنار نماد بزنید."
      : "نمادی پیدا نشد.";
    const cell = makeCell("state-cell", message);
    cell.colSpan = 5;
    row.append(cell);
    rowsElement.append(row);
    return;
  }

  for (const market of markets) {
    const base = market.symbol.replace("USDT", "");
    const row = document.createElement("tr");
    if (market.symbol === selectedSymbol) row.classList.add("selected");
    row.addEventListener("click", () => selectSymbol(market.symbol));

    const asset = document.createElement("td");
    const assetBlock = document.createElement("div");
    assetBlock.className = "asset";
    const icon = document.createElement("span");
    icon.className = "coin-icon";
    icon.textContent = base.slice(0, 3);
    const nameBlock = document.createElement("div");
    const name = document.createElement("div");
    name.className = "coin-name";
    name.textContent = names[base] || base;
    const pair = document.createElement("div");
    pair.className = "coin-pair";
    pair.textContent = `${base} / USDT`;
    nameBlock.append(name, pair);
    const favorite = document.createElement("button");
    favorite.className = `favorite-button${favorites.has(market.symbol) ? " is-favorite" : ""}`;
    favorite.type = "button";
    favorite.textContent = favorites.has(market.symbol) ? "★" : "☆";
    favorite.setAttribute("aria-label", favorites.has(market.symbol) ? `حذف ${base} از علاقه‌مندی‌ها` : `افزودن ${base} به علاقه‌مندی‌ها`);
    favorite.addEventListener("click", event => {
      event.stopPropagation();
      if (favorites.has(market.symbol)) favorites.delete(market.symbol);
      else favorites.add(market.symbol);
      saveFavorites();
      displayMarkets();
    });
    assetBlock.append(favorite, icon, nameBlock);
    asset.append(assetBlock);
    row.append(asset);

    row.append(makeCell("price", `${numberFormat.format(market.price)} USDT`));
    const change = makeCell(`change ${market.changePercent >= 0 ? "positive" : "negative"}`, `${market.changePercent >= 0 ? "+" : ""}${market.changePercent.toFixed(2)}%`);
    row.append(change);
    row.append(makeCell("high-low", `${numberFormat.format(market.high)}  /  ${numberFormat.format(market.low)}`));
    row.append(makeCell("volume", `${compactFormat.format(market.quoteVolume)} USDT`));
    rowsElement.append(row);
  }
}

async function loadMarkets() {
  try {
    const response = await fetch("/api/markets");
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "خطا در دریافت قیمت‌ها.");
    clearError(marketError);
    currentMarkets = result;
    displayMarkets();
    renderMarketOverview(result);
    updatedElement.textContent = `آخرین به‌روزرسانی: ${new Intl.DateTimeFormat("fa-IR", { hour: "2-digit", minute: "2-digit", second: "2-digit" }).format(new Date())}`;
  } catch (error) {
    showError(marketError, error.message);
  }
}

function renderMarketOverview(markets) {
  const gainers = markets.filter(market => market.changePercent > 0).length;
  const losers = markets.filter(market => market.changePercent < 0).length;
  document.querySelector("#market-breadth").textContent = `${gainers} صعودی · ${losers} نزولی`;

  if (!markets.length) return;
  const sorted = [...markets].sort((a, b) => b.changePercent - a.changePercent);
  const gainer = sorted[0];
  const loser = sorted[sorted.length - 1];
  document.querySelector("#market-gainer").textContent = gainer.symbol.replace("USDT", "");
  document.querySelector("#market-gainer-change").textContent = `+${gainer.changePercent.toFixed(2)}٪`;
  document.querySelector("#market-loser").textContent = loser.symbol.replace("USDT", "");
  document.querySelector("#market-loser-change").textContent = `${loser.changePercent.toFixed(2)}٪`;
}

function displayMarkets() {
  const query = searchInput.value.trim().toUpperCase();
  const visible = currentMarkets
    .filter(market => (currentView === "all" || favorites.has(market.symbol)) && market.symbol.includes(query))
    .sort((a, b) => {
      const left = a[sortKey];
      const right = b[sortKey];
      return (typeof left === "string" ? left.localeCompare(right) : left - right) * sortDirection;
    });
  renderMarkets(visible);
}

async function loadChart() {
  try {
    const params = new URLSearchParams({ symbol: selectedSymbol, interval: selectedInterval });
    const response = await fetch(`/api/klines?${params}`);
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "خطا در دریافت نمودار.");
    clearError(chartError);
    const base = selectedSymbol.replace("USDT", "");
    chartTitle.replaceChildren();
    chartTitle.append(document.createTextNode(base));
    const quote = document.createElement("span");
    quote.textContent = " / USDT";
    chartTitle.append(quote);
    const context = document.querySelector("#price-chart").getContext("2d");
    if (chart) chart.destroy();
    const gradient = context.createLinearGradient(0, 0, 0, 240);
    gradient.addColorStop(0, "rgba(40, 214, 160, 0.23)");
    gradient.addColorStop(1, "rgba(40, 214, 160, 0)");
    chart = new Chart(context, {
      type: "line",
      data: {
        labels: result.map(point => new Date(point.time).toLocaleDateString("fa-IR", { month: "short", day: "numeric" })),
        datasets: [{
          data: result.map(point => point.close),
          borderColor: "#28d6a0",
          backgroundColor: gradient,
          fill: true,
          tension: 0.32,
          pointRadius: 0,
          pointHitRadius: 12,
          borderWidth: 2
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false }, tooltip: { mode: "index", intersect: false } },
        interaction: { mode: "index", intersect: false },
        scales: {
          x: { grid: { display: false }, ticks: { color: "#75849a", maxTicksLimit: 8, maxRotation: 0 } },
          y: { position: "right", grid: { color: "rgba(255,255,255,.055)" }, ticks: { color: "#75849a", maxTicksLimit: 5, callback: value => numberFormat.format(value) } }
        }
      }
    });
  } catch (error) {
    showError(chartError, error.message);
  }
}

async function loadAnalysis() {
  const params = new URLSearchParams({ symbol: selectedSymbol, interval: selectedInterval });
  try {
    const response = await fetch(`/api/analysis?${params}`);
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "خطا در دریافت تحلیل.");
    clearError(analysisError);
    document.querySelector("#analysis-symbol").textContent = `${selectedSymbol.replace("USDT", "")} / USDT`;
    document.querySelector("#analysis-interval").textContent = intervalLabels[selectedInterval];
    const trend = document.querySelector("#analysis-trend");
    trend.textContent = result.trend === "up" ? "رو به بالا" : result.trend === "down" ? "رو به پایین" : "ترکیبی";
    trend.className = result.trend === "up" ? "positive" : result.trend === "down" ? "negative" : "";
    trend.title = result.trendLabel;
    document.querySelector("#analysis-rsi").textContent = numberFormat.format(result.rsi14);
    document.querySelector("#analysis-rsi-note").textContent = result.rsiLabel;
    const momentum = document.querySelector("#analysis-momentum");
    momentum.textContent = `${result.momentumPercent >= 0 ? "+" : ""}${result.momentumPercent.toFixed(2)}٪`;
    momentum.className = result.momentumPercent >= 0 ? "positive" : "negative";
    document.querySelector("#analysis-range").textContent = `${numberFormat.format(result.support)} / ${numberFormat.format(result.resistance)}`;
  } catch (error) {
    showError(analysisError, error.message);
  }
}

function selectSymbol(symbol) {
  selectedSymbol = symbol;
  loadChart();
  loadAnalysis();
}

let searchTimer;
searchInput.addEventListener("input", () => {
  clearTimeout(searchTimer);
  searchTimer = setTimeout(loadMarkets, 180);
});
document.querySelectorAll(".intervals button").forEach(button => {
  button.addEventListener("click", () => {
    document.querySelector(".intervals button.active")?.classList.remove("active");
    button.classList.add("active");
    selectedInterval = button.dataset.interval;
    loadChart();
    loadAnalysis();
  });
});
document.querySelectorAll(".sort-button").forEach(button => {
  button.addEventListener("click", () => {
    const nextKey = button.dataset.sort;
    if (sortKey === nextKey) sortDirection *= -1;
    else {
      sortKey = nextKey;
      sortDirection = nextKey === "symbol" ? 1 : -1;
    }
    document.querySelectorAll(".sort-button").forEach(item => {
      item.querySelector("span").textContent = "";
      item.closest("th").removeAttribute("aria-sort");
    });
    button.querySelector("span").textContent = sortDirection === 1 ? "↑" : "↓";
    button.closest("th").setAttribute("aria-sort", sortDirection === 1 ? "ascending" : "descending");
    displayMarkets();
  });
});
document.querySelectorAll(".view-switch button").forEach(button => {
  button.addEventListener("click", () => {
    document.querySelector(".view-switch button.active")?.classList.remove("active");
    button.classList.add("active");
    currentView = button.dataset.view;
    displayMarkets();
  });
});
document.querySelector("#refresh").addEventListener("click", () => {
  loadMarkets();
  loadChart();
  loadAnalysis();
});
document.addEventListener("keydown", event => {
  if (event.key === "/" && document.activeElement !== searchInput) {
    event.preventDefault();
    searchInput.focus();
  }
});

loadMarkets();
loadChart();
loadAnalysis();
setInterval(loadMarkets, 60_000);
