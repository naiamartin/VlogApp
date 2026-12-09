// SYSTEM test: real browser -> React front end -> FastAPI -> database
// Start both servers first (uvicorn + npm run dev) and then: npx cypress run

// A fresh user per run: usernames are unique and a user can add one entry per day.
const stamp = Date.now();
const user = {
  email: `testcy-${stamp}@example.com`,
  username: `testcy-${stamp}`,
  password: "password",
};

function logIn(username, password) {
  // Logs in user
  cy.visit("/login");
  cy.get("#username").type(username);
  cy.get("#password").type(password);
  cy.contains("button", "Submit").click();
}

describe("Blog app - full user journey", () => {
  before(() => {
    // Registers the user straight through the API (skips the Supabase avatar upload)
    cy.request("POST", `${Cypress.env("backendUrl")}/users/`, user);
  });

  it("rejects a wrong password", () => {
    logIn(user.username, "wrong-password");
    cy.get(".auth-error").should("contain", "Username or password is incorrect.");
    cy.url().should("include", "/login");
  });

  it("logs in, writes an entry, sees it on the shelf and logs out", () => {
    logIn(user.username, user.password);
    cy.url().should("include", "/profile");

    // Visit "my archive" and see there are no entries yet.
    cy.contains("a", "My archive").click();
    cy.url().should("include", "/archive");
    cy.contains("No entries yet.");

    cy.contains("a", "New entry").click();
    cy.get("#title").type("My first entry");
    cy.get("#text").type("Written by Cypress");
    cy.contains("button", "Save entry").click();

    // Saved -> back on the archive with the new entry on the shelf
    cy.url().should("include", "/archive");
    cy.get(".bookcase").contains("My first entry").click();
    cy.url().should("include", "/blog/");

    // Log out and check the protected page is closed again
    cy.visit("/profile");
    cy.contains("button", "Log out").click();
    cy.url().should("include", "/login");
    cy.visit("/profile");
    cy.url().should("include", "/login");
  });
});