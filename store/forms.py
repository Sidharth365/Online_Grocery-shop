from django import forms

from .models import Review


class ReviewForm(forms.ModelForm):
    rating = forms.ChoiceField(
        choices=[(5, "5 - Excellent"), (4, "4 - Very good"), (3, "3 - Good"), (2, "2 - Fair"), (1, "1 - Poor")],
        widget=forms.RadioSelect(attrs={"class": "rating-input"}),
    )

    class Meta:
        model = Review
        fields = ["rating", "title", "comment"]
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "Summarise your experience (optional)"}),
            "comment": forms.Textarea(attrs={"rows": 4, "placeholder": "How was the quality and freshness?"}),
        }

    def clean_comment(self):
        comment = self.cleaned_data["comment"].strip()
        if len(comment) < 10:
            raise forms.ValidationError("Please write at least 10 characters.")
        return comment
