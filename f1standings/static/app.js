const form = document.querySelector("#standings-form");
const calculate = document.querySelector("#calculate");
const resultsTitle = document.querySelector("#results-title");
const resultsRange = document.querySelector("#results-range");
const resultsRounds = document.querySelector("#results-rounds");
const resultsStart = document.querySelector("#results-start");
const resultsMessage = document.querySelector("#results-message");
const resultOptions = document.querySelector("#result-options");
const categoryButtons = resultOptions.querySelectorAll("button");
const resultsTable = document.querySelector("#results-table");
const resultsBody = document.querySelector("#results-body");
const competitorHeading = document.querySelector("#competitor-heading");
const resultRow = document.querySelector("#result-row");

let result;

function showCategory(category) {
  const isDrivers = category === "drivers";
  const entries = result.standings[category];
  const topPoints = Number(entries[0]?.points);

  resultsTitle.textContent = isDrivers ? "Drivers’ Championship" : "Constructors’ Championship";
  competitorHeading.textContent = isDrivers ? "Driver" : "Constructor";
  for (const button of categoryButtons) {
    button.setAttribute("aria-pressed", String(button.dataset.category === category));
  }

  const rows = entries.map(({ rank, name, team, points, wins }) => {
    const row = resultRow.content.firstElementChild.cloneNode(true);
    row.classList.toggle("leader", rank === 1);
    row.querySelector(".rank").textContent = rank;
    row.querySelector(".competitor-name").textContent = name;

    const teamName = row.querySelector(".team-name");
    teamName.textContent = team;
    teamName.hidden = !team;

    row.querySelector(".points-value").textContent = points;
    const pointsShare = topPoints > 0 ? Math.max(0, Number(points)) / topPoints : 0;
    row.querySelector(".points-bar").style.width = `${pointsShare * 100}%`;
    row.querySelector(".wins").textContent = wins;
    return row;
  });
  resultsBody.replaceChildren(...rows);
}

function showResults(data) {
  result = data;
  const categories = Object.keys(result.standings);
  const { year, start_round, end_round, start_race_name } = result;
  const rounds = start_round === end_round
    ? `Round ${start_round}`
    : `Rounds ${start_round}–${end_round}`;

  resultsRounds.textContent = `${year} season · ${rounds}`;
  resultsStart.textContent = start_race_name
    ? `First included race · ${start_race_name}`
    : "The start round is included.";
  showCategory(categories.includes("drivers") ? "drivers" : "constructors");
  resultOptions.hidden = categories.length < 2;
  resultsRange.hidden = false;
  resultsMessage.hidden = true;
  resultsTable.hidden = false;
}

function showMessage(message, isError = false) {
  resultsTitle.textContent = "Standings";
  resultsRange.hidden = true;
  resultOptions.hidden = true;
  resultsTable.hidden = true;
  resultsMessage.classList.toggle("error", isError);
  resultsMessage.textContent = message;
  resultsMessage.hidden = false;
}

for (const button of categoryButtons) {
  button.addEventListener("click", () => showCategory(button.dataset.category));
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (calculate.disabled) return;

  const { year, start, end, type } = form.elements;
  const params = new URLSearchParams({
    year: year.valueAsNumber,
    start: start.valueAsNumber,
    end: end.value === "" ? "" : end.valueAsNumber,
    type: type.value,
  });

  calculate.disabled = true;
  calculate.textContent = "Calculating…";
  showMessage("Fetching standings from Jolpica F1…");

  try {
    const response = await fetch(`${form.action}?${params}`);
    const data = await response.json();
    if (response.ok) {
      showResults(data);
    } else {
      showMessage(data.error, true);
    }
  } catch {
    showMessage("Could not reach the standings server. Try again in a moment.", true);
  } finally {
    calculate.disabled = false;
    calculate.textContent = "Calculate standings";
  }
});

form.requestSubmit();
