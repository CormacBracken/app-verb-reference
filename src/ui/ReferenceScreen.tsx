import { useEffect, useReducer } from 'react';
import { FlatList, Image, Modal, Text, TextInput, Pressable, ScrollView, StyleSheet, View } from 'react-native';
import { StatusBar } from 'expo-status-bar';
import type { Application } from '../application/index.ts';
import { chooseCustomTensePreset, chooseTensePreset, customTensePresetId, selectedTensePresetId,
  toggleTenseCategory } from '../application/preferences.ts';
import type { BuildDefinition } from '../linguistic/contracts.ts';
import type { LocalizedText, TextKey } from '../text/index.ts';
import { categoryTint, formsEmptyState, groupPresentation } from './presentation.ts';
import { settingsModalVisibility } from './settingsModal.ts';

export function ReferenceScreen({ application, build, text }: { application?: Application; build: BuildDefinition; text: LocalizedText }) {
  const [, render] = useReducer(n => n + 1, 0);
  const [settingsVisible, updateSettings] = useReducer(settingsModalVisibility, false);
  useEffect(() => application?.subscribe(render), [application]);
  const state = application?.snapshot();
  const t = (key: TextKey) => text.get(key, state?.userLanguage ?? 'en');
  const activeProfile = build.profiles.find(profile => profile.id === state?.preferences.profileId);
  const customPresetId = customTensePresetId(build);
  const selectedPresetId = state ?
    selectedTensePresetId(state.preferences) : undefined;
  const customSelected = selectedPresetId === customPresetId;
  const noCategoriesSelected = state?.preferences.categoryIds.length === 0;
  const emptyForms = state ? formsEmptyState(state.status, state.groups.length,
    state.preferences.categoryIds.length) : 'none';
  return <View style={styles.screen}>
    <StatusBar style="dark" />
    <View style={styles.titleRow}>
      <Text style={styles.title}>{t('title')}</Text>
      {state && <Pressable testID="open-settings" accessibilityRole="button" accessibilityLabel={t('openSettings')}
        accessibilityState={{ expanded: settingsVisible }} onPress={() => updateSettings('open')}
        style={styles.settingsButton}>
        <Image source={require('../../assets/settings.png')} style={styles.settingsButtonIcon} accessible={false} />
      </Pressable>}
    </View>
    <TextInput testID="verb-search" accessibilityLabel={t('search')} placeholder={t('search')} style={styles.search}
      value={state?.query ?? ''} onChangeText={value => application?.setQuery(value)} autoCapitalize="none" />
    {activeProfile && <Text testID="current-profile" style={styles.currentProfile}>
      {t(activeProfile.headingKey as TextKey)}
    </Text>}
    {noCategoriesSelected && <View testID="empty-selection" accessibilityLiveRegion="polite"
      style={styles.emptySelection}>
      <Text accessibilityRole="header" style={styles.emptySelectionTitle}>{t('noFormsSelected')}</Text>
      <Text style={styles.emptySelectionText}>{t('noFormsSelectedHint')}</Text>
      <Pressable testID="empty-selection-settings" accessibilityRole="button"
        accessibilityLabel={t('chooseTenses')} onPress={() => updateSettings('open')}
        style={styles.emptySelectionButton}>
        <Text style={styles.emptySelectionButtonText}>{t('chooseTenses')}</Text>
      </Pressable>
    </View>}
    {state && <Modal visible={settingsVisible} transparent animationType="fade" statusBarTranslucent
      onRequestClose={() => updateSettings('back')}>
      <View style={styles.modalRoot}>
        <Pressable testID="settings-backdrop" accessible={false} importantForAccessibility="no"
          onPress={() => updateSettings('outside')} style={StyleSheet.absoluteFill} />
        <View testID="settings-dialog" role="dialog" aria-modal={true} accessibilityViewIsModal={true}
          accessibilityLabelledBy="settings-heading" style={styles.dialog}>
          <View style={styles.settingsHeader}>
            <Text nativeID="settings-heading" accessibilityRole="header" style={styles.settingsLabel}>{t('settings')}</Text>
            <Pressable testID="settings-done" accessibilityRole="button" onPress={() => updateSettings('done')}
              style={styles.doneButton}>
              <Text style={styles.doneText}>{t('done')}</Text>
            </Pressable>
          </View>
          <ScrollView testID="settings-scroll" style={styles.settingsScroll} nestedScrollEnabled>
            <Text style={styles.settingLabel}>{t('profile')}</Text>
            <View style={styles.choices}>
              {build.profiles.map(profile => {
                const selected = state.preferences.profileId === profile.id;
                return <Pressable key={profile.id} testID={`profile-${profile.id}`} accessibilityRole="button"
                  accessibilityState={{ selected }} onPress={() => { void application?.savePreferences({
                    ...state.preferences, profileId: profile.id }); }}
                  style={[styles.choice, selected && styles.choiceSelected]}>
                  <Text style={[styles.choiceText, selected && styles.choiceTextSelected]}>{t(profile.headingKey as TextKey)}</Text>
                </Pressable>;
              })}
            </View>
            <Text style={styles.settingLabel}>{t('tenses')}</Text>
            <View style={styles.choices}>
              {build.presets.map(preset => {
                const selected = selectedPresetId === preset.id;
                const label = preset.id === `${build.targetLanguage}:all` ? t('allTenses') : t('commonTenses');
                return <Pressable key={preset.id} testID={`preset-${preset.id}`} accessibilityRole="button"
                  accessibilityState={{ selected }} onPress={() => { void application?.savePreferences(
                    chooseTensePreset(state.preferences, preset)); }}
                  style={[styles.choice, selected && styles.choiceSelected]}>
                  <Text style={[styles.choiceText, selected && styles.choiceTextSelected]}>{label}</Text>
                </Pressable>;
              })}
              <Pressable testID="preset-custom" accessibilityRole="button"
                accessibilityState={{ selected: customSelected }}
                onPress={() => { void application?.savePreferences(chooseCustomTensePreset(build, state.preferences)); }}
                style={[styles.choice, customSelected && styles.choiceSelected]}>
                <Text style={[styles.choiceText, customSelected && styles.choiceTextSelected]}>{t('customTenses')}</Text>
              </Pressable>
            </View>
            <Text style={styles.settingLabel}>{t('individualTenses')}</Text>
            <View style={styles.choices}>
              {build.categories.map(category => {
                const selected = state.preferences.categoryIds.includes(category.id);
                return <Pressable key={category.id} testID={`category-${category.id}`} accessibilityRole="checkbox"
                  accessibilityLabel={t(category.headingKey as TextKey)}
                  accessibilityState={{ checked: selected }} onPress={() => { void application?.savePreferences(
                    toggleTenseCategory(build, state.preferences, category.id)); }}
                  style={[styles.choice, selected && styles.choiceSelected]}>
                  <Text style={[styles.choiceText, selected && styles.choiceTextSelected]}>{t(category.headingKey as TextKey)}</Text>
                </Pressable>;
              })}
            </View>
            {state.preferences.categoryIds.length === 0 && <Text style={styles.settingNote}>{t('noCategories')}</Text>}
          </ScrollView>
        </View>
      </View>
    </Modal>}
    {state?.notice && <Text accessibilityRole="alert">{state.notice}</Text>}
    <FlatList style={styles.list} data={state?.entries ?? []} keyExtractor={entry => entry.id}
      extraData={state} initialNumToRender={12} maxToRenderPerBatch={12} windowSize={7}
      removeClippedSubviews
      ListEmptyComponent={!state ? <Text>{t('loading')}</Text> : <Text>{t('empty')}</Text>}
      renderItem={({ item: entry }) => <View style={[styles.entry, state?.expandedId === entry.id && styles.entryOpen]}>
        <Pressable testID={`entry-${entry.id}`} accessibilityRole="button" accessibilityState={{ expanded: state?.expandedId === entry.id }}
          onPress={() => { void application?.toggleEntry(entry.id); }} style={styles.button}>
          <View style={styles.entryText}>
            <Text style={styles.verb}>{entry.infinitive}</Text>
            {entry.shortMeaning && <Text style={styles.meaning}>{entry.shortMeaning}</Text>}
          </View>
          <Text style={styles.expansionIcon} accessible={false}>{state?.expandedId === entry.id ? '−' : '+'}</Text>
        </Pressable>
        {state?.expandedId === entry.id && <View style={styles.detail}>
          {state.status === 'loading' && <Text>{t('loading')}</Text>}
          {state.status === 'error' && <Text accessibilityRole="alert">{t('loadError')}</Text>}
          {emptyForms === 'selection-empty' && <Text testID="expanded-empty-selection">
            {t('noFormsSelectedHint')}
          </Text>}
          {emptyForms === 'no-forms' && <Text testID="no-forms">{t('noForms')}</Text>}
          {build.categories.map(category => {
            const groups = state.groups.filter(group => group.categoryId === category.id);
            const [backgroundColor, borderLeftColor] = categoryTint(category.headingKey);
            return groups.length > 0 && <View key={category.id} style={styles.category}>
              <Text accessibilityRole="header" style={styles.heading}>{t(category.headingKey as TextKey)}</Text>
              {groups.map(group => {
                const presentation = groupPresentation(group, build.subjects, t('formalSingular'));
                return <View key={group.cells[0]?.id} style={[styles.group, { backgroundColor, borderLeftColor }]}>
                  {presentation.subject !== '' && <Text style={styles.subject}>{presentation.subject}</Text>}
                  {group.alternatives.length > 0 && <Text style={styles.form}>{group.alternatives.join(' · ')}</Text>}
                  {presentation.details.map(line => <Text style={styles.gloss} key={line.key}>{line.text}</Text>)}
                </View>;
              })}
            </View>;
          })}
        </View>}
      </View>} />
  </View>;
}
const styles = StyleSheet.create({
  screen: { flex: 1, paddingHorizontal: 18, paddingTop: 40, paddingBottom: 12, backgroundColor: '#f8f6f0' },
  titleRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 8, marginBottom: 6 },
  title: { flexShrink: 1, fontSize: 25, fontWeight: '700', letterSpacing: -0.5, color: '#173a38' },
  settingsButton: { width: 48, height: 48, alignItems: 'center', justifyContent: 'center' },
  settingsButtonIcon: { width: 28, height: 28, tintColor: '#173a38' },
  search: { minHeight: 48, paddingVertical: 8, paddingHorizontal: 14, borderWidth: 1,
    borderColor: '#a8b8ac', borderRadius: 10, backgroundColor: '#ffffff', color: '#173a38', marginBottom: 4 },
  currentProfile: { fontSize: 12, fontWeight: '600', color: '#986047', marginBottom: 8 },
  emptySelection: { padding: 14, marginBottom: 12, borderWidth: 1, borderColor: '#c7a86b',
    borderRadius: 8, backgroundColor: '#f6edd8' },
  emptySelectionTitle: { fontSize: 16, fontWeight: '700', color: '#5c4318', marginBottom: 4 },
  emptySelectionText: { fontSize: 13, color: '#635132' },
  emptySelectionButton: { alignSelf: 'flex-start', minHeight: 48, justifyContent: 'center',
    marginTop: 8, paddingHorizontal: 14, borderRadius: 24, backgroundColor: '#173a38' },
  emptySelectionButtonText: { fontSize: 13, fontWeight: '600', color: '#ffffff' },
  list: { flex: 1 },
  modalRoot: { flex: 1, justifyContent: 'center', padding: 20, backgroundColor: '#152b1d66' },
  dialog: { width: '100%', maxWidth: 420, maxHeight: '85%', alignSelf: 'center', padding: 18,
    borderWidth: 1, borderColor: '#c7d1c8', borderRadius: 16, backgroundColor: '#faf9f5' },
  settingsHeader: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between',
    gap: 12, marginBottom: 6 },
  doneButton: { minWidth: 48, minHeight: 48, alignItems: 'center', justifyContent: 'center',
    paddingHorizontal: 12, borderWidth: 1, borderColor: '#8a9c98', borderRadius: 24 },
  doneText: { fontSize: 13, fontWeight: '600', color: '#173a38' },
  settingsScroll: { flexShrink: 1 },
  settingsLabel: { fontSize: 15, fontWeight: '700', color: '#173a38' },
  settingLabel: { fontSize: 12, fontWeight: '600', color: '#4f615e', marginTop: 4 },
  settingNote: { fontSize: 12, color: '#4f615e', marginTop: 4 },
  choices: { flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 4, marginBottom: 4 },
  choice: { borderWidth: 1, borderColor: '#8a9c98', borderRadius: 16, paddingVertical: 7, paddingHorizontal: 12 },
  choiceSelected: { backgroundColor: '#173a38', borderColor: '#173a38' },
  choiceText: { fontSize: 12, color: '#173a38' },
  choiceTextSelected: { color: '#ffffff' },
  entry: { borderTopWidth: 1, borderColor: '#dce1d8' }, entryOpen: { backgroundColor: '#ffffff' },
  button: { minHeight: 48, paddingVertical: 10, paddingHorizontal: 12, flexDirection: 'row', alignItems: 'center', gap: 12 },
  entryText: { flex: 1 }, expansionIcon: { fontSize: 24, color: '#a05a3f' },
  verb: { fontSize: 21, fontWeight: '600', color: '#173a38' }, detail: { paddingHorizontal: 12, paddingBottom: 12 },
  meaning: { fontSize: 14, color: '#4f615e', marginTop: 1 },
  category: { marginTop: 14 }, heading: { fontSize: 16, fontWeight: '700', color: '#173a38', marginBottom: 5 },
  group: { borderLeftWidth: 3, borderTopRightRadius: 6, borderBottomRightRadius: 6,
    paddingVertical: 7, paddingHorizontal: 10, marginVertical: 3 },
  subject: { fontSize: 14, color: '#526357' },
  form: { fontSize: 19, fontWeight: '600' }, gloss: { fontSize: 14, color: '#526357', marginTop: 3 },
});
