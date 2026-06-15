from __future__ import annotations

import manager.run.status_view as status_view


class StatusWorkflow:
    def run(self) -> None:
        status_view.server_view_lines(emit=True)
