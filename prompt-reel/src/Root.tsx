import React from 'react';
import {Composition, Still} from 'remotion';
import {Reel} from './Reel';
import W from './words.json';
export const FPS = 30;
export const Root: React.FC = () => (
  <>
    <Composition id="Reel" component={Reel} durationInFrames={Math.ceil(W.total * FPS)} fps={FPS} width={1080} height={1920} />
  </>
);
