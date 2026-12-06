import { useCallback, useState } from 'react';
import { PreviewModal, type ModalIntent } from '../components/common/PreviewModal';
import { AboutSection } from '../components/marketing/AboutSection';
import { FeatureSection } from '../components/marketing/FeatureSection';
import { FinalCtaSection } from '../components/marketing/FinalCtaSection';
import { HeroSection } from '../components/marketing/HeroSection';
import { MethodologySection } from '../components/marketing/MethodologySection';
import { ProductShowcase } from '../components/marketing/ProductShowcase';
import { RiskIntelligenceSection } from '../components/marketing/RiskIntelligenceSection';
import { WorkflowSection } from '../components/marketing/WorkflowSection';
import { MarketingLayout } from '../layouts/MarketingLayout';

export function LandingPage() {
  const [modalIntent, setModalIntent] = useState<ModalIntent>(null);

  const handleInspectHeroPreview = useCallback(() => {
    const el = document.getElementById('product') ?? document.getElementById('hero-preview');
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }, []);

  return (
    <MarketingLayout onOpenModal={setModalIntent}>
      <HeroSection onOpenModal={setModalIntent} />
      <ProductShowcase />
      <WorkflowSection />
      <FeatureSection />
      <MethodologySection />
      <RiskIntelligenceSection />
      <AboutSection />
      <FinalCtaSection onOpenModal={setModalIntent} />
      <PreviewModal
        intent={modalIntent}
        onClose={() => setModalIntent(null)}
        onInspectHeroPreview={handleInspectHeroPreview}
      />
    </MarketingLayout>
  );
}
