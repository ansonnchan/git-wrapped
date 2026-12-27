import { Mascot } from '../components/Mascot';
import { NameForm } from '../components/NameForm';

export default function Home() {
  return (
    <div className="hello">
      <h1>Git Wrapped</h1>
      <p>A year well spent. Probably.</p>
      <NameForm button="Let's see" />
      <Mascot mood="large" snowman="still" />
      <small>An independent project, not affiliated with GitHub or Git</small>
    </div>
  );
}
