/// <reference path="../pb_data/types.d.ts" />
// One row per reader per chapter: what they wrote for each level, and how many are solved.
// The rules let a signed-in reader see and change their own rows and nobody else's.
migrate((app) => {
  const users = app.findCollectionByNameOrId("users");
  const own = "user = @request.auth.id";
  app.save(new Collection({
    type: "base",
    name: "progress",
    listRule: own,
    viewRule: own,
    createRule: `@request.auth.id != "" && ${own}`,
    // a row cannot be handed to another reader
    updateRule: `${own} && (@request.body.user:isset = false || @request.body.user = @request.auth.id)`,
    deleteRule: own,
    fields: [
      { name: "user", type: "relation", required: true, collectionId: users.id, maxSelect: 1, cascadeDelete: true },
      { name: "chapter", type: "text", required: true, max: 40, pattern: "^[a-z0-9_-]+$" },
      // { sources: { "Not": "def Not(a): ..." }, levels: ["Not", ...], done: 3, of: 4 }
      { name: "data", type: "json", maxSize: 200000 },
      { name: "updated", type: "autodate", onCreate: true, onUpdate: true },
    ],
    indexes: ["CREATE UNIQUE INDEX idx_progress_user_chapter ON progress (user, chapter)"],
  }));
}, (app) => {
  app.delete(app.findCollectionByNameOrId("progress"));
});
