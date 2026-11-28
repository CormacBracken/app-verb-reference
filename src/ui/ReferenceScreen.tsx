import { useEffect, useReducer } from 'react';
import { FlatList, Modal, Text, TextInput, Pressable, ScrollView, StyleSheet, View } from 'react-native';
import { StatusBar } from 'expo-status-bar';
import type { Application } from '../application/index.ts';
import { chooseCustomTensePreset, chooseTensePreset, customTensePresetId, selectedTensePresetId,
  toggleTenseCategory } from '../application/preferences.ts';
import type { BuildDefinition } from '../linguistic/contracts.ts';
import type { LocalizedText, TextKey } from '../text/index.ts';
import { formsEmptyState, groupDetailLines } from './presentation.ts';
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
        <Text style={styles.settingsButtonText}>{t('settingsButton')}</Text>
      </Pressable>}
    </View>
    <Text style={styles.fixture}>{build.fixture ? t('fixture') : t('corpus')}</Text>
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
            <Text style={styles.settingNote}>{t('latinAmericanNote')}</Text>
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
            <Text style={styles.settingLabel}>{t('glosses')}</Text>
            <View style={styles.choices}>
              <Pressable testID="toggle-glosses" accessibilityRole="switch"
                accessibilityLabel={t('showGlosses')}
                accessibilityState={{ checked: state.preferences.showGlosses }}
                onPress={() => { void application?.savePreferences({
                  ...state.preferences, showGlosses: !state.preferences.showGlosses }); }}
                style={[styles.choice, state.preferences.showGlosses && styles.choiceSelected]}>
                <Text style={[styles.choiceText, state.preferences.showGlosses && styles.choiceTextSelected]}>
                  {t('showGlosses')}
                </Text>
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
      renderItem={({ item: entry }) => <View style={styles.entry}>
        <Pressable testID={`entry-${entry.id}`} accessibilityRole="button" accessibilityState={{ expanded: state?.expandedId === entry.id }}
          onPress={() => { void application?.toggleEntry(entry.id); }} style={styles.button}>
          <Text style={styles.verb}>{entry.infinitive}</Text>
          {entry.shortMeaning && <Text style={styles.meaning}>{entry.shortMeaning}</Text>}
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
            return groups.length > 0 && <View key={category.id}>
              <Text accessibilityRole="header" style={styles.heading}>{t(category.headingKey as TextKey)}</Text>
              {groups.map(group => <View key={group.cells[0]?.id} style={styles.group}>
                {group.alternatives.length > 0 && <Text style={styles.form}>{group.alternatives.join(' · ')}</Text>}
                {groupDetailLines(group, build.subjects, state.preferences.showGlosses)
                  .map(line => <Text key={line.key}>{line.text}</Text>)}
              </View>)}
            </View>;
          })}
        </View>}
      </View>} />
  </View>;
}
const styles = StyleSheet.create({
  screen: { flex: 1, paddingHorizontal: 20, paddingTop: 48, paddingBottom: 24, backgroundColor: '#faf9f5' },
  titleRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 12 },
  title: { fontSize: 28, fontWeight: '700', color: '#173a38' },
  settingsButton: { minWidth: 48, minHeight: 48, alignItems: 'center', justifyContent: 'center',
    paddingHorizontal: 12, borderWidth: 1, borderColor: '#8a9c98', borderRadius: 24 },
  settingsButtonText: { fontSize: 13, fontWeight: '600', color: '#173a38' },
  fixture: { fontSize: 13, color: '#635132', marginVertical: 12 },
  search: { padding: 14, borderWidth: 1, borderColor: '#617976', borderRadius: 8, marginBottom: 4 },
  currentProfile: { fontSize: 13, color: '#4f615e', marginBottom: 12 },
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
  entry: { borderBottomWidth: 1, borderColor: '#d0d9d5' }, button: { paddingVertical: 18 },
  verb: { fontSize: 21, color: '#173a38' }, detail: { paddingBottom: 20 },
  meaning: { fontSize: 14, color: '#4f615e', marginTop: 4 },
  heading: { fontSize: 16, fontWeight: '700', marginVertical: 12 },
  group: { backgroundColor: '#e9efec', padding: 12, marginBottom: 8, borderRadius: 6 },
  form: { fontSize: 19, fontWeight: '600', marginVertical: 4 },
});
