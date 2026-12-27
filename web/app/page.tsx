import { Hello } from '../components/Hello';
import { NameForm } from '../components/NameForm';

export default function Home() {
  return (
    <Hello title={<>Git <span className="gold">Wrapped</span></>} mood="large" snowman="still">
      <p>A year well spent. Probably.</p>
      <NameForm button="Let's see" />
    </Hello>
  );
}
