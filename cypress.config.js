const { defineConfig } = require("cypress");

module.exports = defineConfig({
  e2e: {
    baseUrl: "http://localhost:5173", // Vite dev server (front end)
    env: { backendUrl: "http://localhost:8000" }, // FastAPI
    supportFile: false,
  },
});