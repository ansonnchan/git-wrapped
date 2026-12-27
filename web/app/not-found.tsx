import Link from 'next/link';
import { Hello } from '../components/Hello';

export default function NotFound() {
  return (
    <Hello note title="Lost?" mood="puzzled">
      <p>there’s nothing out here but snow.</p>
      <div className="row">
        <Link className="go" href="/">Head home</Link>
      </div>
    </Hello>
  );
}
