import React from "react";

export function SupremeCourtGeometry(props: React.SVGProps<SVGSVGElement>) {
  return (
    <svg viewBox="0 0 400 300" fill="none" xmlns="http://www.w3.org/2000/svg" {...props}>
      <path d="M200 40 L60 120 L340 120 Z" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" />
      <rect x="80" y="120" width="240" height="20" stroke="currentColor" strokeWidth="2" />
      <g stroke="currentColor" strokeWidth="2">
        <line x1="100" y1="140" x2="100" y2="240" />
        <line x1="140" y1="140" x2="140" y2="240" />
        <line x1="180" y1="140" x2="180" y2="240" />
        <line x1="220" y1="140" x2="220" y2="240" />
        <line x1="260" y1="140" x2="260" y2="240" />
        <line x1="300" y1="140" x2="300" y2="240" />
      </g>
      <rect x="60" y="240" width="280" height="30" stroke="currentColor" strokeWidth="2" />
      <rect x="40" y="270" width="320" height="20" stroke="currentColor" strokeWidth="2" />
      <path d="M200 80 A 15 15 0 0 1 200 110 A 15 15 0 0 1 200 80 Z" stroke="currentColor" strokeWidth="2" />
    </svg>
  );
}

export function BalanceScales(props: React.SVGProps<SVGSVGElement>) {
  return (
    <svg viewBox="0 0 100 100" fill="none" xmlns="http://www.w3.org/2000/svg" {...props}>
      <path d="M30 90 L70 90 L65 80 L35 80 Z" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" />
      <line x1="50" y1="80" x2="50" y2="20" stroke="currentColor" strokeWidth="2" />
      <circle cx="50" cy="15" r="5" stroke="currentColor" strokeWidth="2" />
      <line x1="20" y1="30" x2="80" y2="30" stroke="currentColor" strokeWidth="2" className="origin-center transition-transform duration-1000 ease-out" />
      <circle cx="50" cy="30" r="2" fill="currentColor" />
      <g stroke="currentColor" strokeWidth="1.5">
        <line x1="20" y1="30" x2="10" y2="60" />
        <line x1="20" y1="30" x2="30" y2="60" />
        <path d="M5 60 Q 20 70 35 60 Z" strokeWidth="2" />
      </g>
      <g stroke="currentColor" strokeWidth="1.5">
        <line x1="80" y1="30" x2="70" y2="60" />
        <line x1="80" y1="30" x2="90" y2="60" />
        <path d="M65 60 Q 80 70 95 60 Z" strokeWidth="2" />
      </g>
    </svg>
  );
}

export function DocumentStack(props: React.SVGProps<SVGSVGElement>) {
  return (
    <svg viewBox="0 0 100 100" fill="none" xmlns="http://www.w3.org/2000/svg" {...props}>
      <rect x="25" y="25" width="45" height="60" rx="2" stroke="currentColor" strokeWidth="2" fill="transparent" className="transform -rotate-6 origin-bottom-left" />
      <rect x="35" y="15" width="45" height="60" rx="2" stroke="currentColor" strokeWidth="2" fill="transparent" />
      <g stroke="currentColor" strokeWidth="1.5" opacity="0.6">
        <line x1="45" y1="30" x2="70" y2="30" />
        <line x1="45" y1="40" x2="70" y2="40" />
        <line x1="45" y1="50" x2="60" y2="50" />
      </g>
    </svg>
  );
}

export function ReasoningNetwork(props: React.SVGProps<SVGSVGElement>) {
  return (
    <svg viewBox="0 0 200 200" fill="none" xmlns="http://www.w3.org/2000/svg" {...props}>
      <circle cx="100" cy="40" r="6" fill="currentColor" />
      <circle cx="50" cy="100" r="4" fill="currentColor" opacity="0.8" />
      <circle cx="150" cy="100" r="4" fill="currentColor" opacity="0.8" />
      <circle cx="100" cy="160" r="6" fill="currentColor" />
      <g stroke="currentColor" strokeWidth="1.5" opacity="0.5" strokeDasharray="4 4">
        <line x1="100" y1="46" x2="50" y2="96" />
        <line x1="100" y1="46" x2="150" y2="96" />
        <line x1="50" y1="104" x2="100" y2="154" />
        <line x1="150" y1="104" x2="100" y2="154" />
        <line x1="54" y1="100" x2="146" y2="100" />
      </g>
    </svg>
  );
}
