import { createRoot } from "react-dom/client";
import { StartPage } from "./pages/StartPage";

const root = document.getElementById("root");
if (root === null) {
  throw new Error("Missing #root element");
}
createRoot(root).render(<StartPage />);
