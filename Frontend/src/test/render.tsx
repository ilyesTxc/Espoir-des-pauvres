import { render } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createMemoryRouter, RouterProvider, useLocation } from "react-router";
import { App } from "../App";
import { Providers } from "../Root";

function Address() {
  const { pathname, search } = useLocation();
  return <output data-testid="address">{pathname + search}</output>;
}

/** The whole application at `path`, with a user who types and clicks. */
export function renderApp(path: string) {
  const user = userEvent.setup();
  const router = createMemoryRouter(
    [{ path: "*", element: (<><App /><Address /></>) }],
    { initialEntries: [path] },
  );
  const view = render(
    <Providers>
      <RouterProvider router={router} />
    </Providers>,
  );
  return { user, ...view };
}
