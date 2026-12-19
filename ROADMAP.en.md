# Coffee Scheduler roadmap

[Русский](ROADMAP.md) · [Project brief (RU)](REQUIREMENTS.ru.md) · [Test scenarios (RU)](USAGE.ru.md#проверка-после-загрузки-данных)

## Next up

- [ ] **Schedule.** Show when a shift was published and last edited. Add a history to the shift details showing who changed each field and its previous and new values.
- [ ] **Shift preferences.** Add a “My preferences” view with pending, approved and declined requests. Let managers give a reason when declining. Notify the employee of the decision.
- [ ] **Notifications.** Limit the manager’s inbox and unread count to their own messages. Notify both employees when a manager declines a swap after the coworker has agreed.
- [ ] **Profile.** Show job title, employment status and vacation status. Display medical and certification results in Russian.
- [ ] **Reports.** Use published shifts to calculate planned hours and overtime. Check that drafts have no effect on the report or CSV export.

## Before the project presentation

- [ ] Show the time and café for both shifts in each swap request, along with the approval stage and final decision.
- [ ] Test shift and preference forms, swaps, clock-in and clock-out, profiles and reports on a phone. Check that buttons stay accessible with the keyboard open.
- [ ] Prepare architecture and data model diagrams. Use two cafés to explain how we identify coworkers on a shift and calculate hours worked.

## Later

- [ ] Preview the shift count before publishing a week’s schedule for one café.
- [ ] Add Playwright tests to CI covering publication, edits and reconfirmation in separate manager and employee sessions.
- [ ] Enable password recovery on the sign-in page.
