import { createBrowserRouter, RouterProvider } from "react-router-dom";
import { Nav } from "./Nav.tsx";

export const router = createBrowserRouter([{ path: "/", element: <Nav /> }]);
export const Root = () => <RouterProvider router={router} />;
