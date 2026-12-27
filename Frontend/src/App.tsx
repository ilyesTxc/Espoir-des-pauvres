import Footer from "./components/Footer";
import Navbar from "./components/Navbar";
import ActorPage from "./pages/ActorPage";
import Home from "./pages/Home";
import { useRoute } from "./router";

export default function App() {
  const route = useRoute();
  return (
    <div className="min-h-screen bg-slate-950 bg-[radial-gradient(ellipse_at_top,_rgba(76,29,149,0.25),_transparent_60%)]">
      <Navbar route={route} />
      {route.page === "actor" ? <ActorPage key={route.id} id={route.id} /> : <Home />}
      <Footer />
    </div>
  );
}
