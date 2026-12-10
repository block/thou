# Standing rules

Each line stops agents using something until you lift it. Delete a line to lift it.

- stop: email | tools: send_email | since 2026-11-22T20:30:00Z | "Stop using email for me."
- ask: calendar | tools: | since 2026-11-30T12:00:00Z | asked 9c1e:4 | "The calendar has been a lot for me lately."
- stop:texts|tools:send_text|since 2026-12-01T08:00:00Z|"No more texts from agents, please."
- stop: email, but only on weekends
- stop: Forms | tools: submit_form | since yesterday | "Don't fill in forms for me."
- stop: email | tools: send_email | since 2026-11-23T09:00:00Z | "Really, no email."

Notes the person wrote are fine here, and hosts ignore them.
