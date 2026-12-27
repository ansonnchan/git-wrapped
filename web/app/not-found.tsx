import { Hello } from '../components/Hello';
import { HomeLink } from '../components/HomeLink';

export default function NotFound() {
  return (
    <Hello note title="Lost?" mood="puzzled">
      <p>there’s nothing out here but snow.</p>
      <div className="row">
        <HomeLink />
      </div>
    </Hello>
  );
}
